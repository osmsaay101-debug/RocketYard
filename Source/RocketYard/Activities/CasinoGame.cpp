#include "Activities/CasinoGame.h"

#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/DockNpc.h"
#include "Activities/BlackjackTable.h"
#include "Activities/DiceDealer.h"
#include "Activities/PrizeWheel.h"
#include "Activities/RouletteTable.h"
#include "Activities/SlotMachine.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/RYLookTypes.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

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

	/** Who plays under this key now; null: he is not here */
	APS_Prisoner* StateOf(const UWorld* World, const FString& Key)
	{
		const AGameStateBase* Island = World && !Key.IsEmpty() ? World->GetGameState() : nullptr;
		if (Island)
		{
			for (APlayerState* State : Island->PlayerArray)
			{
				APS_Prisoner* Prisoner = Cast<APS_Prisoner>(State);
				if (IsValid(Prisoner) && Prisoner->GetPlayerKey() == Key)
				{
					return Prisoner;
				}
			}
		}
		return nullptr;
	}
}

// ------------------------------------------------------------------------------------------------- the money (G-153)

FCasinoPayee::FCasinoPayee(const ACH_Prisoner* Prisoner)
{
	if (IsValid(Prisoner))
	{
		Pawn = const_cast<ACH_Prisoner*>(Prisoner);
		State = Prisoner->GetPlayerState<APS_Prisoner>();
		Key = State.IsValid() ? State->GetPlayerKey() : FString();
		Name = State.IsValid() ? State->GetPlayerName() : FString();
	}
}

bool FCasinoPayee::IsSame(const FCasinoPayee& Other) const
{
	return Key == Other.Key && State.HasSameIndexAndSerialNumber(Other.State) && (!Key.IsEmpty() || Pawn.HasSameIndexAndSerialNumber(Other.Pawn));
}

ACH_Prisoner* FCasinoPayee::Body() const
{
	return State.IsValid() ? State->GetPawn<ACH_Prisoner>() : Pawn.Get();
}

void ACasinoGame::PayPlayer(UWorld* World, const FCasinoPayee& Who, int32 Coins)
{
	if (Coins <= 0 || !World)
	{
		return;
	}
	APS_Prisoner* State = Who.State.IsValid() ? Who.State.Get() : RYCasinoShip::StateOf(World, Who.Key); // or he has come back
	const ACH_Prisoner* Body = State ? State->GetPawn<ACH_Prisoner>() : Who.Pawn.Get();
	UCOMP_PrisonerStash* Stash = IsValid(Body) ? Body->GetStashComponent() : nullptr;
	// ACH_Prisoner::UnPossessed has taken the old stash into the record: that is what the next body, the logout and the save go by
	if (State && (State->IsRecordPending() || !Stash))
	{
		FRYPrisonerRecord Record = State->BuildRecord(nullptr);
		Record.Coins += Coins;
		State->SetPendingRecord(Record);
	}
	else if (Stash)
	{
		Stash->AddPersonalCoins(Coins);
	}
	else if (UCasinoDebts* Debts = World->GetSubsystem<UCasinoDebts>())
	{
		Debts->Owe(Who, Coins);
	}
}

void ACasinoGame::EndRound(UWorld* World, const TCHAR* Game, const FCasinoPayee& Who, int32 Stake, int32 Back)
{
	UE_LOG(LogTemp, Log, TEXT("RY casino: %s, %s, stake $%d, payout $%d"), Game, *Who.Name, Stake, Back);
	PayPlayer(World, Who, Back);
	RYStats::Add(Who.State.IsValid() ? Who.State.Get() : World ? RYCasinoShip::StateOf(World, Who.Key) : nullptr, ERYStat::Gambled, Back - Stake); // G-173
	const ACasinoShipBase* Ship = World && IsBigWin(Rules(), Stake, Back) ? RYCasinoShip::ShipOf(World) : nullptr;
	if (!Ship)
	{
		return;
	}
	const ACH_Prisoner* Winner = Who.Body();
	const FString Message = FString::Printf(TEXT("%s %s oyununda $%d kazandı!"), Who.Name.IsEmpty() ? TEXT("Biri") : *Who.Name, Game, Back - Stake);
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		if (*It != Winner && Ship->Voyage->IsAboard(*It))
		{
			TellPrisoner(*It, Message, ENotifySeverity::Success);
		}
	}
}

void ACasinoGame::GiveBack(UWorld* World, const TCHAR* Game, const FCasinoPayee& Who, int32 Stake, const TCHAR* Why)
{
	if (Stake > 0)
	{
		UE_LOG(LogTemp, Log, TEXT("RY casino: %s, %s, stake $%d given back"), Game, *Who.Name, Stake);
		PayPlayer(World, Who, Stake);
		TellPrisoner(Who.Body(), FString::Printf(TEXT("%s $%d bahsin geri verildi."), Why, Stake));
	}
}

void ACasinoGame::CutRound(UWorld* World, const TCHAR* Game, const FCasinoPayee& Who, int32 Stake, int32 Back)
{
	if (Back > Stake)
	{
		EndRound(World, Game, Who, Stake, Back);
	}
	else
	{
		GiveBack(World, Game, Who, Stake, TEXT("Oyun yarıda kaldı,"));
	}
}

void ACasinoGame::ServerRefundAll(UWorld* World, TMap<FString, FRYPrisonerRecord>& Records)
{
	if (!World)
	{
		return;
	}
	for (TActorIterator<ACasinoGame> It(World); It; ++It)
	{
		It->ServerCutShort();
	}
	for (TActorIterator<ADiceDealer> It(World); It; ++It)
	{
		It->ServerCutShort();
	}
	if (UCasinoDebts* Debts = World->GetSubsystem<UCasinoDebts>())
	{
		Debts->MoveTo(Records);
	}
}

bool ACasinoGame::IsBigWin(const FCasinoRulesRow& Law, int32 Stake, int32 Back)
{
	return Stake > 0 && Back > Stake && (Back >= Stake * Law.BigWinTimes || Back - Stake >= Law.BigWinCoins);
}

void UCasinoDebts::Owe(const FCasinoPayee& Who, int32 Coins)
{
	if (Who.Key.IsEmpty() || Coins <= 0)
	{
		return;
	}
	Owed.FindOrAdd(Who.Key) += Coins;
	UE_LOG(LogTemp, Log, TEXT("RY casino: %s has left, $%d wait for him"), *Who.Name, Coins);
	if (!GetWorld()->GetTimerManager().IsTimerActive(LookTimer))
	{
		GetWorld()->GetTimerManager().SetTimer(LookTimer, this, &UCasinoDebts::Look, 1.f, true);
	}
}

void UCasinoDebts::Look()
{
	for (auto It = Owed.CreateIterator(); It; ++It)
	{
		const APS_Prisoner* State = RYCasinoShip::StateOf(GetWorld(), It.Key());
		const ACH_Prisoner* Body = State ? State->GetPawn<ACH_Prisoner>() : nullptr;
		if (Body)
		{
			const int32 Coins = It.Value();
			It.RemoveCurrent();
			ACasinoGame::PayPlayer(GetWorld(), FCasinoPayee(Body), Coins);
			if (APC_PrisonerController* Player = Cast<APC_PrisonerController>(Body->GetController()))
			{
				Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kumarhane: yarım kalan oyunundan $%d aldın."), Coins)), ENotifySeverity::Success);
			}
		}
	}
	if (Owed.Num() == 0)
	{
		GetWorld()->GetTimerManager().ClearTimer(LookTimer);
	}
}

void UCasinoDebts::MoveTo(TMap<FString, FRYPrisonerRecord>& Records)
{
	for (auto It = Owed.CreateIterator(); It; ++It)
	{
		if (FRYPrisonerRecord* Record = Records.Find(It.Key()))
		{
			Record->Coins += It.Value();
			It.RemoveCurrent();
		}
		else if (const APS_Prisoner* State = RYCasinoShip::StateOf(GetWorld(), It.Key()))
		{
			FCasinoPayee Who; // back, but without a body yet
			Who.State = const_cast<APS_Prisoner*>(State);
			const int32 Coins = It.Value();
			It.RemoveCurrent();
			ACasinoGame::PayPlayer(GetWorld(), Who, Coins);
		}
	}
}

// =====================================================================================================================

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
	if (InteractBox)
	{
		PlayRange = FMath::Max(PlayRange, RangeOf(*InteractBox));
	}
	OnRep_Row();
}

float ACasinoGame::RangeOf(const UBoxComponent& Box)
{
	constexpr float Look = 250.f, EyesUp = 100.f; // the interact range, and how far the body's middle is above the game's floor
	const FVector Middle = Box.GetRelativeLocation().GetAbs(), Half = Box.GetUnscaledBoxExtent();
	const float Corner = static_cast<float>(FVector2D(Middle.X + Half.X, Middle.Y + Half.Y).Size());
	return FMath::Sqrt(FMath::Square(Corner + Look) + FMath::Square(EyesUp));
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

float ACasinoGame::SecondsToCastOff() const
{
	const AGS_IslandState* Island = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	const ACasinoShipBase* Ship = IsOpen() ? RYCasinoShip::ShipOf(GetWorld()) : nullptr;
	return Island && Ship ? Island->GetPhaseTimeRemaining() - Ship->Voyage->LeaveSeconds - Ship->LeaveBeforeDawnSeconds : 0.f; // as UCOMP_BoatVoyage::IsTimeToLeave
}

void ACasinoGame::StartWatch()
{
	FTimerManager& Timers = GetWorldTimerManager();
	if (!Timers.IsTimerActive(WatchTimer))
	{
		Timers.SetTimer(WatchTimer, FTimerDelegate::CreateWeakLambda(this, [this]
		{
			if (!ServerWatch())
			{
				GetWorldTimerManager().ClearTimer(WatchTimer);
			}
		}), 1.f, true);
	}
}

void ACasinoGame::SendIdlerAway(ACH_Prisoner* Prisoner)
{
	if (IsAt(Prisoner))
	{
		TellPrisoner(Prisoner, TEXT("Oynamıyorsan yerini başkasına bırak."));
		Prisoner->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Finished);
	}
}

void ACasinoGame::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	const ACasinoShipBase* Ship = RYCasinoShip::ShipOf(GetWorld());
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!HasAuthority() || !Tactile || !Ship || Prisoner->IsTased() || IsAt(Prisoner))
	{
		return;
	}
	// G-153: whoever is refused is told why
	if (!Ship->Voyage->IsAboard(Prisoner))
	{
		Tell(Player, TEXT("Önce gemiye bin."));
		return;
	}
	if (!CanPlay(Player))
	{
		Tell(Player, TEXT("Biraz daha yaklaş."));
		return;
	}
	if (Tactile->GetActiveStation() || Prisoner->IsSeated())
	{
		Tell(Player, TEXT("Önce şimdiki işini bırak."));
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

void ACasinoGame::UseFelt(UStaticMeshComponent* Piece)
{
	const FName Cloth(TEXT("ShipK_Fabric"));
	UMaterialInterface* Felt = Piece && Piece->GetMaterialIndex(Cloth) != INDEX_NONE
		? LoadCasinoAsset<UMaterialInterface>(TEXT("/Game/Art/Ships/Casino/M_Casino_Felt.M_Casino_Felt")) : nullptr;
	if (Felt)
	{
		Piece->SetMaterialByName(Cloth, Felt);
	}
}

UStaticMeshComponent* ACasinoGame::AddPart(const TCHAR* Name, const TCHAR* Mesh, const FVector& Place)
{
	UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(Place);
	Part->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Ships/Casino/%s.%s"), Mesh, Mesh)));
	if (FCString::Strstr(Mesh, TEXT("Rotor")))
	{
		UseFelt(Part); // the numbers on both wheels; the ball and the chips keep their full white
	}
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
	TableLight->SetRelativeLocation(FVector(105.f, 40.f, 212.f)); // G-355: over the middle of the cloth, not before the croupier's face
	TableLight->SetIntensityUnits(ELightUnits::Lumens);
	TableLight->SetIntensity(170.f);
	TableLight->SetAttenuationRadius(450.f);
	TableLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.42f));
	TableLight->SetSpecularScale(0.05f); // G-117, G-168: its mirror image lay as a white spot on the cards and the cloth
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
	JackpotSound = CasinoSound(TEXT("SFX_Casino_Jackpot"));
}

void ACasinoTable::BeginPlay()
{
	Super::BeginPlay();
	FDockNpc::PlayIdle(DealerMesh);
}

void ACasinoTable::DressDealer(const FRYShipFitRow& Fit)
{
	// the edges of roulette_table and blackjack_table in build_ship_casino_g50.py
	const bool bRoulette = GetRow() && GetRow()->Kind == ECasinoGame::Roulette;
	FDockNpc::DressCroupier(DealerMesh, Fit, bRoulette ? 1 : 2, bRoulette ? 96.7f : 96.4f);
}

void ACasinoTable::ChipSound(const FVector& Local, float Volume) const
{
	PlayAt(ChipSounds.Num() > 0 ? ChipSounds[FMath::RandRange(0, ChipSounds.Num() - 1)].Get() : nullptr, ERYProcSfx::Click, Local, Volume, FMath::FRandRange(0.95f, 1.08f));
}

void ACasinoTable::WinBurst(const FVector& Local, int32 Count) const
{
	if (!IsHidden())
	{
		URYTactileFX::Burst(this, GetActorTransform().TransformPosition(Local), GetActorUpVector(), FRYBurstParams::Chips(FLinearColor(0.95f, 0.68f, 0.18f), Count));
	}
}

FString ACasinoTable::ChipText(const TArray<int32>& Values, int32 Choice)
{
	return Values.IsValidIndex(Choice) ? FString::Printf(TEXT("$%d"), Values[Choice]) : FString(TEXT("geri al"));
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
