#include "Activities/CasinoGame.h"

#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/DockNpc.h"
#include "Activities/BlackjackTable.h"
#include "Activities/PrizeWheel.h"
#include "Activities/RouletteTable.h"
#include "Activities/SlotMachine.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

namespace RYCasinoShip
{
	const UDataTable* GamesTable()
	{
		return LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CasinoGames.DT_CasinoGames"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}

	const ACasinoShipBase* ShipOf(const UWorld* World)
	{
		for (TActorIterator<ACasinoShipBase> It(World); It; ++It)
		{
			return *It;
		}
		return nullptr;
	}
}

ACasinoGame::ACasinoGame()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	SetNetUpdateFrequency(10.f);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

const FCasinoRulesRow& ACasinoGame::Rules()
{
	static const FCasinoRulesRow Fallback;
	const UDataTable* Table = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CasinoRules.DT_CasinoRules"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	const FCasinoRulesRow* Found = Table ? Table->FindRow<FCasinoRulesRow>(TEXT("Default"), TEXT("Casino"), false) : nullptr;
	return Found && Found->SlotStakes.Num() > 0 && Found->WheelPrizes.Num() > 0 && Found->RouletteChips.Num() > 0 && Found->BlackjackChips.Num() > 0 ? *Found : Fallback;
}

void ACasinoGame::SpawnAll(ACasinoShipBase& Ship)
{
	const UDataTable* Table = RYCasinoShip::GamesTable();
	if (!Table || !Ship.HasAuthority())
	{
		return;
	}
	for (const FName Name : Table->GetRowNames())
	{
		const FCasinoGameRow* Game = Table->FindRow<FCasinoGameRow>(Name, TEXT("Casino"), false);
		UClass* Class = !Game ? nullptr
			: Game->Kind == ECasinoGame::Slot ? ASlotMachine::StaticClass()
			: Game->Kind == ECasinoGame::Wheel ? APrizeWheel::StaticClass()
			: Game->Kind == ECasinoGame::Blackjack ? ABlackjackTable::StaticClass()
			: ARouletteTable::StaticClass();
		const FTransform At(Ship.GetActorLocation());
		if (ACasinoGame* New = Class ? Ship.GetWorld()->SpawnActorDeferred<ACasinoGame>(Class, At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn) : nullptr)
		{
			New->Row = Name;
			New->FinishSpawning(At);
		}
	}
}

const FCasinoGameRow* ACasinoGame::GetRow() const
{
	const UDataTable* Table = Row.IsNone() ? nullptr : RYCasinoShip::GamesTable();
	return Table ? Table->FindRow<FCasinoGameRow>(Row, TEXT("Casino"), false) : nullptr;
}

void ACasinoGame::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ACasinoGame, Row, COND_InitialOnly);
}

void ACasinoGame::BeginPlay()
{
	Super::BeginPlay();
	OnRep_Row();
}

void ACasinoGame::OnRep_Row()
{
	for (TActorIterator<ACasinoShipBase> It(GetWorld()); It; ++It)
	{
		It->TakeAboard(this);
	}
}

void ACasinoGame::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!TickGame(DeltaSeconds))
	{
		SetActorTickEnabled(false);
	}
}

bool ACasinoGame::IsOpen() const
{
	const AGS_IslandState* Island = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	const ACasinoShipBase* Ship = GetWorld() ? RYCasinoShip::ShipOf(GetWorld()) : nullptr;
	return Island && Island->CurrentPhase == EDayPhase::Night && Ship && Ship->Voyage->IsDocked();
}

void ACasinoGame::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	const ACasinoShipBase* Ship = RYCasinoShip::ShipOf(GetWorld());
	if (!HasAuthority() || !Prisoner || !CanPlay(Player) || !Ship || !Ship->Voyage->IsAboard(Prisoner))
	{
		return;
	}
	const URYTactileComponent* Tactile = Prisoner->GetTactileComponent();
	if (!Tactile || Tactile->GetActiveStation() || Prisoner->IsSeated())
	{
		return;
	}
	if (Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		Tell(Player, TEXT("Önce elindekini bırak."));
		return;
	}
	if (!IsOpen())
	{
		Tell(Player, TEXT("Kumarhane gece açılır."));
		return;
	}
	ServerUse(Player, Prisoner);
}

void ACasinoGame::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	LocalPlayer = Prisoner;
	WakeUp();
}

void ACasinoGame::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	LocalPlayer.Reset();
	WakeUp();
}

double ACasinoGame::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* State = World ? World->GetGameState() : nullptr;
	return State ? State->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

bool ACasinoGame::IsAt(const ACH_Prisoner* Prisoner) const
{
	const URYTactileComponent* Tactile = IsValid(Prisoner) ? Prisoner->GetTactileComponent() : nullptr;
	return Tactile && Tactile->IsWorkingAt(this);
}

int32 ACasinoGame::CoinsOf(const ACH_Prisoner* Prisoner)
{
	const UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	return Stash ? Stash->PersonalBlackMarketCoins : 0;
}

bool ACasinoGame::TakeCoins(ACH_Prisoner* Prisoner, int32 Amount)
{
	UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	return Stash && Amount > 0 && Stash->SpendPersonalCoins(Amount);
}

void ACasinoGame::PayCoins(ACH_Prisoner* Prisoner, int32 Amount)
{
	UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	if (Stash && Amount > 0)
	{
		Stash->AddPersonalCoins(Amount);
	}
}

void ACasinoGame::TellPrisoner(const ACH_Prisoner* Prisoner, const FString& Message, ENotifySeverity Severity)
{
	if (IsValid(Prisoner))
	{
		Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), Message, Severity);
	}
}

FString ACasinoGame::NameOf(const ACH_Prisoner* Prisoner)
{
	const APlayerState* State = IsValid(Prisoner) ? Prisoner->GetPlayerState() : nullptr;
	const FString Name = State ? State->GetPlayerName() : FString();
	return Name.IsEmpty() ? FString(TEXT("Oyuncu")) : Name;
}

void ACasinoGame::PlayAt(USoundBase* Sound, ERYProcSfx Fallback, const FVector& Local, float Volume, float Pitch) const
{
	if (!IsHidden() && URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Sound(this, Sound, Fallback, GetActorTransform().TransformPosition(Local), Volume, Pitch);
	}
}

USoundBase* ACasinoGame::CasinoSound(const TCHAR* Name)
{
	return LoadCasinoAsset<USoundBase>(*FString::Printf(TEXT("/Game/Audio/Casino/%s.%s"), Name, Name));
}

UStaticMeshComponent* ACasinoGame::AddPart(const TCHAR* Name, const TCHAR* Mesh, const FVector& Place)
{
	UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(Place);
	Part->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Ships/Casino/%s.%s"), Mesh, Mesh)));
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetCanEverAffectNavigation(false);
	Part->SetCullDistance(3000.f);
	return Part;
}

// =====================================================================================================================

ACasinoTable::ACasinoTable()
{
	DealerMesh = FDockNpc::Create(this, RootComponent, FVector::ZeroVector);
	TableLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("TableLight"));
	TableLight->SetupAttachment(RootComponent);
	TableLight->SetRelativeLocation(FVector(60.f, 40.f, 200.f));
	TableLight->SetIntensityUnits(ELightUnits::Lumens);
	TableLight->SetIntensity(300.f); // it hangs close over cards and faces
	TableLight->SetAttenuationRadius(450.f);
	TableLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.42f));
	TableLight->SetSpecularScale(0.15f); // G-117: its mirror image lay as a white spot on the cards and the cloth
	TableLight->SetCastShadows(false);
	TableLight->MaxDrawDistance = 5000.f;
	TableLight->MaxDistanceFadeRange = 1000.f;
	static const TCHAR* Kinds[NumChipKinds] = { TEXT("100"), TEXT("50"), TEXT("25"), TEXT("10"), TEXT("5") };
	for (const TCHAR* Kind : Kinds)
	{
		UInstancedStaticMeshComponent* Chips = CreateDefaultSubobject<UInstancedStaticMeshComponent>(*FString::Printf(TEXT("Chips%s"), Kind));
		Chips->SetupAttachment(RootComponent);
		Chips->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Ships/Casino/SM_Casino_Chip_%s.SM_Casino_Chip_%s"), Kind, Kind)));
		Chips->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Chips->SetCanEverAffectNavigation(false);
		Chips->SetCullDistances(1500, 2000);
		Chips->bDisableCollision = true;
		ChipMeshes.Add(Chips);
	}
	for (const TCHAR* Name : { TEXT("SFX_Casino_Chip_01"), TEXT("SFX_Casino_Chip_02"), TEXT("SFX_Casino_Chip_03") })
	{
		if (USoundBase* Sound = CasinoSound(Name))
		{
			ChipSounds.Add(Sound);
		}
	}
	SweepSound = CasinoSound(TEXT("SFX_Casino_ChipsSweep"));
	WinSound = CasinoSound(TEXT("SFX_Casino_Win"));
}

void ACasinoTable::BeginPlay()
{
	Super::BeginPlay();
	FDockNpc::PlayIdle(DealerMesh);
}

void ACasinoTable::DressDealer(USkeletalMesh* Body, UAnimSequence* Idle)
{
	FDockNpc::Dress(DealerMesh, Body, Idle);
}

void ACasinoTable::ChipSound(const FVector& Local, float Volume) const
{
	PlayAt(ChipSounds.Num() > 0 ? ChipSounds[FMath::RandRange(0, ChipSounds.Num() - 1)].Get() : nullptr, ERYProcSfx::Click, Local, Volume, FMath::FRandRange(0.95f, 1.08f));
}

FString ACasinoTable::ChipText(const TArray<int32>& Values, int32 Choice)
{
	return Values.IsValidIndex(Choice) ? FString::Printf(TEXT("$%d"), Values[Choice]) : FString(TEXT("Geri Al"));
}

void ACasinoTable::AddStack(const FVector& At, int32 Amount, float Turn)
{
	static const int32 Worth[NumChipKinds] = { 100, 50, 25, 10, 5 };
	FRandomStream Mess(static_cast<int32>(At.X * 13.0 + At.Y * 131.0));
	int32 Height = 0;
	for (int32 Kind = 0; Kind < NumChipKinds; ++Kind)
	{
		for (; Amount >= Worth[Kind] || (Kind == NumChipKinds - 1 && Amount > 0 && Height == 0); Amount -= Worth[Kind], ++Height)
		{
			const FVector Shift(Mess.FRandRange(-0.12f, 0.12f), Mess.FRandRange(-0.12f, 0.12f), Height * ChipHeight);
			ChipsNow[Kind].Emplace(FRotator(0.f, Turn + Mess.FRandRange(0.f, 360.f), 0.f), At + Shift);
			if (Height > 24)
			{
				return;
			}
		}
	}
}

void ACasinoTable::ShowChips()
{
	for (int32 Kind = 0; Kind < NumChipKinds; ++Kind)
	{
		TArray<FTransform>& Now = ChipsNow[Kind];
		TArray<FTransform>& Shown = ChipsShown[Kind];
		bool bSame = Now.Num() == Shown.Num();
		for (int32 i = 0; bSame && i < Now.Num(); ++i)
		{
			bSame = Now[i].Equals(Shown[i], 0.001);
		}
		if (!bSame)
		{
			UInstancedStaticMeshComponent* Chips = ChipMeshes[Kind];
			if (Now.Num() == Shown.Num())
			{
				Chips->BatchUpdateInstancesTransforms(0, Now, false, true, true);
			}
			else
			{
				Chips->ClearInstances();
				Chips->AddInstances(Now, false);
			}
			Swap(Now, Shown);
		}
		Now.Reset();
	}
}
