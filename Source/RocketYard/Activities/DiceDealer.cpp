#include "Activities/DiceDealer.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

ADiceDealer::ADiceDealer()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	DealerMesh = FDockNpc::Create(this, RootComponent, FVector::ZeroVector);
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(50.f, 0.f, 92.f), FVector(90.f, 50.f, 92.f));

	TableMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TableMesh"));
	TableMesh->SetupAttachment(RootComponent);
	TableMesh->SetRelativeLocation(FVector(85.f, 0.f, 0.f));
	TableMesh->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
	TableMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> TableFinder(TEXT("/Game/Art/Props/Gameplay/SM_ArmWrestleTable.SM_ArmWrestleTable"));
	TableMesh->SetStaticMesh(TableFinder.Object);

	TableLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("TableLight"));
	TableLight->SetupAttachment(RootComponent);
	TableLight->SetRelativeLocation(FVector(60.f, 40.f, 200.f));
	TableLight->SetIntensityUnits(ELightUnits::Lumens);
	TableLight->SetIntensity(700.f);
	TableLight->SetAttenuationRadius(450.f);
	TableLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.42f));
	TableLight->SetCastShadows(false);
}

void ADiceDealer::BeginPlay()
{
	Super::BeginPlay();
	FDockNpc::PlayIdle(DealerMesh);
}

bool ADiceDealer::IsOpen() const
{
	const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	return IslandState && IslandState->CurrentPhase == EDayPhase::Night;
}

void ADiceDealer::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, TEXT("Zar masasina yaklasmalisin veya sok halindesin."));
		}
		return;
	}
	if (!IsOpen())
	{
		Tell(Player, TEXT("Krupiye: Gunduz zar atilmaz. Gece gel."));
		return;
	}
	Player->Client_OpenMiniGame(this);
}

void ADiceDealer::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!Player)
	{
		return;
	}

	if (Value != 25 && Value != 50 && Value != 100)
	{
		Player->Client_MiniGameFeedback(TEXT("Gecersiz bahis tutari ($25, $50 veya $100 olmali)."), false, false);
		return;
	}
	if (!IsOpen())
	{
		Player->Client_MiniGameFeedback(TEXT("Krupiye: Sabah oldu, zar masasi kapandi."), false, true);
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const double* ReadyAt = NextRollTime.Find(Player);
	if (ReadyAt && Now < *ReadyAt)
	{
		Player->Client_MiniGameFeedback(TEXT("Zarlar henuz durmadi, bir saniye bekle."), false, false);
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return;
	}
	if (!Stash->SpendPersonalCoins(Value))
	{
		Player->Client_MiniGameFeedback(TEXT("Cebindeki para bu bahse yetmiyor."), false, false);
		return;
	}
	NextRollTime.Add(Player, Now + 1.0);

	const int32 PlayerA = FMath::RandRange(1, 6);
	const int32 PlayerB = FMath::RandRange(1, 6);
	const int32 House = FMath::RandRange(1, 6) + FMath::RandRange(1, 6);
	const int32 Total = PlayerA + PlayerB;
	const bool bDoubleSix = Total == 12;
	const bool bWon = Total > House || bDoubleSix;
	const int32 Payout = bDoubleSix ? Value * 3 : (bWon ? Value * 2 : 0);
	if (Payout > 0)
	{
		Stash->AddPersonalCoins(Payout);
	}

	const FString Roll = FString::Printf(TEXT("Sen %d+%d=%d, kasa %d. "), PlayerA, PlayerB, Total, House);
	const FString Outcome = bDoubleSix ? FString::Printf(TEXT("DUSES! $%d aldin!"), Payout)
		: bWon ? FString::Printf(TEXT("Kazandin! $%d aldin."), Payout)
		: Total == House ? FString::Printf(TEXT("Beraberlikte kasa alir: -$%d"), Value)
		: FString::Printf(TEXT("Kaybettin: -$%d"), Value);
	Player->Client_MiniGameFeedback(Roll + Outcome, bWon, false, true);
}

FText ADiceDealer::GetInteractPrompt_Implementation() const
{
	return FText::FromString(IsOpen() ? TEXT("[E] Kasaya Karsi Zar At") : TEXT("[E] Zar Masasi (Gece Acilir)"));
}
