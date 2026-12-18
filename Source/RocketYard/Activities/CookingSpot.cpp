#include "Activities/CookingSpot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace
{
	const FName FishMeatId(TEXT("FishMeat"));
	constexpr double GrillUseInterval = 0.25;

	const FLinearColor MeatRaw(0.95f, 0.52f, 0.52f);
	const FLinearColor MeatPale(0.96f, 0.80f, 0.62f);
	const FLinearColor MeatGolden(0.80f, 0.48f, 0.14f);

	/** Raw pink -> pale -> golden */
	FLinearColor MeatColor(float Doneness)
	{
		return Doneness < 0.5f
			? FLinearColor::LerpUsingHSV(MeatRaw, MeatPale, Doneness * 2.f)
			: FMath::Lerp(MeatPale, MeatGolden, (Doneness - 0.5f) * 2.f);
	}

	double GrillServerTime(const UWorld* World)
	{
		const AGameStateBase* State = World ? World->GetGameState() : nullptr;
		return State ? State->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	}

	void TellCook(APC_PrisonerController* Player, const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (Player)
		{
			Player->Client_ShowStatusMessage(FText::FromString(Message), Severity);
		}
	}
}

ACookingSpot::ACookingSpot()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while meat lies on the grill
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(0.f, 0.f, 75.f), FVector(48.f, 48.f, 78.f));
}

void ACookingSpot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACookingSpot, CookState);
}

void ACookingSpot::BeginPlay()
{
	Super::BeginPlay();
	if (URYTactileFX::ShowsCosmetics(this))
	{
		BuildGrill();
		OnRep_CookState(); // a late joiner gets the state before BeginPlay
	}
}

// ---------------------------------------------------------------------------------------------------------------
// Server
// ---------------------------------------------------------------------------------------------------------------

bool ACookingSpot::CanUse(const APC_PrisonerController* Player) const
{
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && !Prisoner->IsTased() && !Stash->bIsInSolitaryCell // (a fainted player counts as tased)
		&& FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) <= UseRange;
}

void ACookingSpot::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority() || !Player || !GetWorld())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	for (auto It = LastUseBy.CreateIterator(); It; ++It)
	{
		if (!It->Key.IsValid() || Now - It->Value >= GrillUseInterval)
		{
			It.RemoveCurrent();
		}
	}
	if (LastUseBy.Contains(Interactor))
	{
		return;
	}
	LastUseBy.Add(Interactor, Now);

	if (!CanUse(Player))
	{
		TellCook(Player, TEXT("Mangala yaklasmalisin veya sok halindesin."));
		return;
	}
	if (CookState.Stage == ERYGrillStage::Ready)
	{
		Eat(Player);
		return;
	}
	if (CookState.Stage == ERYGrillStage::Cooking)
	{
		TellCook(Player, CookedBy.Get() == Player ? TEXT("Et pisiyor, az bekle.") : TEXT("Mangalda baskasi pisiriyor, bekle."));
		return;
	}
	if (Cast<ACH_Prisoner>(Player->GetPawn())->GetStashComponent()->TakeItem(false, FishMeatId, 1) == 0)
	{
		TellCook(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
		return;
	}
	CookedBy = Player;
	SetStage(ERYGrillStage::Cooking);
	GetWorld()->GetTimerManager().SetTimer(CookTimer, this, &ACookingSpot::FinishCooking, FMath::Max(CookSeconds, 0.1f), false);
}

void ACookingSpot::SetStage(ERYGrillStage NewStage)
{
	CookState.Stage = NewStage;
	if (NewStage == ERYGrillStage::Cooking)
	{
		CookState.StartServerTime = GrillServerTime(GetWorld());
	}
	ForceNetUpdate();
	OnRep_CookState(); // the listen-server host gets no OnRep
}

void ACookingSpot::FinishCooking()
{
	APC_PrisonerController* Player = CookedBy.Get();
	CookedBy.Reset();
	if (CanUse(Player))
	{
		Eat(Player);
	}
	else
	{
		SetStage(ERYGrillStage::Ready);
		TellCook(Player, TEXT("Balik eti pisti, mangalda bekliyor. [E] ile ye."));
	}
	SmellAtNight(Player);
}

void ACookingSpot::Eat(APC_PrisonerController* Player)
{
	SetStage(ERYGrillStage::Empty);
	Cast<ACH_Prisoner>(Player->GetPawn())->Heal(HealAmount);
	TellCook(Player, FString::Printf(TEXT("Afiyet olsun! +%d Can"), FMath::RoundToInt(HealAmount)), ENotifySeverity::Success);
}

void ACookingSpot::SmellAtNight(APC_PrisonerController* Player)
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	AAI_GuardPatrol* Guard = Island && Island->CurrentPhase == EDayPhase::Night ? AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 3000.f) : nullptr;
	if (Guard)
	{
		Guard->DirectToLocation(GetActorLocation() + (Guard->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 150.f, 5.f, GetActorLocation());
		TellCook(Player, TEXT("Koku yayildi, gardiyan mangala bakmaya geliyor. Uzaklas!"));
	}
}

// ---------------------------------------------------------------------------------------------------------------
// Every machine
// ---------------------------------------------------------------------------------------------------------------

FText ACookingSpot::GetInteractPrompt_Implementation() const
{
	switch (CookState.Stage)
	{
	case ERYGrillStage::Cooking: return FText::FromString(TEXT("Balik Eti Pisiyor..."));
	case ERYGrillStage::Ready:   return FText::FromString(FString::Printf(TEXT("[E] Pismis Balik Etini Ye (+%d Can)"), FMath::RoundToInt(HealAmount)));
	default:                     return FText::FromString(TEXT("[E] Balik Eti Pisir"));
	}
}

float ACookingSpot::GetDoneness() const
{
	switch (CookState.Stage)
	{
	case ERYGrillStage::Cooking:
		return FMath::Clamp(static_cast<float>((GrillServerTime(GetWorld()) - CookState.StartServerTime) / FMath::Max(CookSeconds, 0.1f)), 0.f, 1.f);
	case ERYGrillStage::Ready:
		return 1.f;
	default:
		return 0.f;
	}
}

void ACookingSpot::OnRep_CookState()
{
	if (!Meat)
	{
		return; // nothing to draw here, or BeginPlay draws it
	}
	const bool bOnGrill = CookState.Stage != ERYGrillStage::Empty;
	const FVector At = GetActorTransform().TransformPosition(GrillOffset);
	if (SeenStage != CookState.Stage)
	{
		if (CookState.Stage == ERYGrillStage::Cooking)
		{
			// it lands on the hot iron
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Steam(6));
			URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.9f, 1.15f);
			SmokeTimer = 0.3f;
			SizzleTimer = 0.6f;
		}
		else if (!bOnGrill)
		{
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Steam(4));
		}
		SeenStage = CookState.Stage;
	}
	Meat->SetVisibility(bOnGrill);
	SetActorTickEnabled(bOnGrill);
	UpdateCookVisuals(0.f);
}

void ACookingSpot::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateCookVisuals(DeltaSeconds);
}

void ACookingSpot::BuildGrill()
{
	// a grate over the flames on two legs from the rim
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	const auto Bar = [this, Cube](const TCHAR* Name, const FVector& Loc, const FVector& SizeCm)
	{
		UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(this, Name);
		B->SetStaticMesh(Cube);
		B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		B->SetupAttachment(RootComponent);
		B->RegisterComponent();
		B->SetRelativeLocation(Loc);
		B->SetRelativeScale3D(SizeCm / 100.f);
		URYTactileFX::Paint(B, FLinearColor(0.05f, 0.05f, 0.055f), 0.15f); // dull iron, not washed out by the fire light
	};
	const float LegH = FMath::Max(4.f, GrillOffset.Z - GrillRimHeight);
	for (int32 i = 0; i < 5; ++i)
	{
		Bar(*FString::Printf(TEXT("GrillBar%d"), i), GrillOffset + FVector(0.f, -16.f + 8.f * i, -1.f), FVector(46.f, 1.2f, 1.2f));
	}
	Bar(TEXT("GrillRailA"), GrillOffset + FVector(-22.f, 0.f, -1.f), FVector(1.6f, 36.f, 1.6f));
	Bar(TEXT("GrillRailB"), GrillOffset + FVector(22.f, 0.f, -1.f), FVector(1.6f, 36.f, 1.6f));
	Bar(TEXT("GrillLegA"), FVector(GrillOffset.X - 22.f, GrillOffset.Y, GrillRimHeight + LegH * 0.5f), FVector(1.6f, 1.6f, LegH));
	Bar(TEXT("GrillLegB"), FVector(GrillOffset.X + 22.f, GrillOffset.Y, GrillRimHeight + LegH * 0.5f), FVector(1.6f, 1.6f, LegH));

	Meat = NewObject<UStaticMeshComponent>(this, TEXT("GrillMeat"));
	Meat->SetStaticMesh(MeatMesh ? MeatMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	Meat->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Meat->SetupAttachment(RootComponent);
	Meat->RegisterComponent();
	Meat->SetRelativeRotation(FRotator(0.f, 20.f, 0.f));
	Meat->SetVisibility(false);
	MeatMid = URYTactileFX::Paint(Meat, MeatRaw, 0.3f); // its own colour reads through the fire light
}

void ACookingSpot::UpdateCookVisuals(float DeltaSeconds)
{
	if (!Meat || CookState.Stage == ERYGrillStage::Empty)
	{
		return;
	}
	const bool bCooking = CookState.Stage == ERYGrillStage::Cooking;
	const float Doneness = GetDoneness();
	if (MeatMid)
	{
		MeatMid->SetVectorParameterValue(TEXT("Color"), MeatColor(Doneness));
	}
	const float Shiver = bCooking ? FMath::Sin(GetWorld()->GetTimeSeconds() * 37.f) * 0.25f * Doneness : 0.f;
	const FVector MeatAt = GrillOffset + FVector(0.f, 0.f, 2.6f);
	Meat->SetRelativeLocation(MeatAt + FVector(0.f, 0.f, Shiver));
	Meat->SetRelativeScale3D(FVector(0.30f, 0.16f, 0.05f) * (1.f - 0.08f * Doneness));
	if (DeltaSeconds <= 0.f)
	{
		return;
	}

	// smoke and sizzle grow as it cooks; cooked meat only steams a little
	const FVector At = GetActorTransform().TransformPosition(MeatAt + FVector(0.f, 0.f, 1.4f));
	SmokeTimer -= DeltaSeconds;
	if (SmokeTimer <= 0.f)
	{
		SmokeTimer = bCooking ? 0.5f - 0.3f * Doneness : 1.2f;
		++LocalSmokePuffs;
		const float Grey = FMath::Lerp(0.75f, 0.35f, Doneness);
		URYTactileFX::Burst(this, At, FVector::UpVector,
			!bCooking || Doneness < 0.25f ? FRYBurstParams::Steam(3) : FRYBurstParams::Smoke(FLinearColor(Grey, Grey, Grey), 3), SmokeNiagara);
	}
	SizzleTimer -= DeltaSeconds;
	if (bCooking && SizzleTimer <= 0.f)
	{
		SizzleTimer = FMath::FRandRange(0.55f, 0.8f);
		URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.35f + 0.4f * Doneness, FMath::FRandRange(0.9f, 1.1f));
	}
}
