#include "Activities/CookingSpot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UI/TaskScreen/RYTaskCooking.h"

namespace
{
	const FName FishMeatId(TEXT("FishMeat"));
}

ACookingSpot::ACookingSpot()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(0.f, 0.f, 75.f), FVector(48.f, 48.f, 78.f));
}

void ACookingSpot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACookingSpot, CookState);
}

void ACookingSpot::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority())
	{
		return;
	}
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, TEXT("Mangala yaklasmalisin veya sok halindesin."));
		}
		return;
	}
	if (!GetPrisoner(Player) || !GetPrisoner(Player)->GetStashComponent())
	{
		return;
	}
	if (GetPrisoner(Player)->GetStashComponent()->CountItem(false, FishMeatId) == 0)
	{
		Tell(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
		return;
	}

	// The meat goes on the grill and the cook's screen opens (one cook at a time)
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (!Tactile)
	{
		return;
	}
	if (CookState.bActive)
	{
		if (CookState.Cook != GetPrisoner(Player))
		{
			Tell(Player, TEXT("Mangalda baskasi pisiriyor, bekle."));
		}
		return;
	}
	if (Tactile->GetActiveStation() != nullptr)
	{
		return; // busy at another station
	}
	UCOMP_PrisonerStash* Stash = GetPrisoner(Player)->GetStashComponent();
	if (!Stash || Stash->CountItem(false, FishMeatId) == 0)
	{
		Tell(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
		return;
	}
	const int32 Flips = CookState.Flips;
	CookState = FRYCookState();
	CookState.bActive = true;
	CookState.Cook = GetPrisoner(Player);
	CookState.Flips = Flips;
	TactileCook = Player;
	SyncTimer = 0.f;
	if (!Tactile->ServerBeginSession(this) || !Tactile->IsWorkingAt(this))
	{
		ClearGrill(); // the screen did not open (another window is up): the meat stays in the bag
		return;
	}
	// the meat is taken now: stepping away later does not give it back
	Stash->TakeItem(false, FishMeatId, 1);
	if (const FRYTaskLogic* Task = Tactile->GetServerTask())
	{
		SyncCook(*Task);
	}
	SetActorTickEnabled(true);
	ForceNetUpdate();
	OnRep_CookState();
}

FText ACookingSpot::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Balik Eti Pisir"));
}

// ---------------------------------------------------------------------------------------------------------------
// G-22: the world side of the cooking screen
// ---------------------------------------------------------------------------------------------------------------

namespace
{
	const FLinearColor MeatRaw(0.95f, 0.52f, 0.52f);
	const FLinearColor MeatPale(0.96f, 0.80f, 0.62f);
	const FLinearColor MeatGolden(0.80f, 0.48f, 0.14f);
	const FLinearColor MeatBurnt(0.05f, 0.04f, 0.035f);
	constexpr float FlipAnimSeconds = 0.32f;
	constexpr float SyncSeconds = 0.2f;
	constexpr float BurntDoneness = 1.25f;

	/** Raw pink -> pale -> golden -> brown -> coal, at the same points as the screen */
	FLinearColor MeatColor(float D)
	{
		const FLinearColor Brown = MeatGolden * 0.7f;
		if (D < 0.4f)
		{
			return FLinearColor::LerpUsingHSV(MeatRaw, MeatPale, FMath::Clamp(D / 0.4f, 0.f, 1.f));
		}
		if (D < 0.7f)
		{
			return FMath::Lerp(MeatPale, MeatGolden, (D - 0.4f) / 0.3f);
		}
		if (D < 1.05f)
		{
			return FMath::Lerp(MeatGolden, Brown, (D - 0.7f) / 0.35f);
		}
		return FMath::Lerp(Brown, MeatBurnt, FMath::Clamp((D - 1.05f) / 0.35f, 0.f, 1.f));
	}
}

void ACookingSpot::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	// RYCooking::EParam
	Out = { CookSpeed, CoalDoneness };
}

void ACookingSpot::SyncCook(const FRYTaskLogic& Logic)
{
	const RYCooking::FLogic& Rules = static_cast<const RYCooking::FLogic&>(Logic);
	CookState.Side = static_cast<uint8>(Rules.Top);
	CookState.bHeld = !Rules.OnGrate();
	CookState.Doneness = static_cast<float>(Rules.OnFire());
	CookState.TopDoneness = static_cast<float>(Rules.Done[Rules.Top]);
	if (Rules.OnGrate())
	{
		const RYCooking::FPoint At = RYCooking::GrateUV(Rules.X, Rules.Y);
		CookState.GrateU = static_cast<float>(At.X);
		CookState.GrateV = static_cast<float>(At.Y);
	}
}

void ACookingSpot::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !CookState.bActive || TactileCook.Get() != PC)
	{
		return;
	}
	if (Event.Id == RYCooking::EvFlip)
	{
		++CookState.Flips;
	}
	SyncCook(Logic);
	ForceNetUpdate();
	OnRep_CookState();
}

void ACookingSpot::ClearGrill()
{
	CookState.bActive = false;
	CookState.Cook = nullptr;
	TactileCook.Reset();
	ForceNetUpdate();
	OnRep_CookState();
}

void ACookingSpot::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	if (!HasAuthority() || !CookState.bActive || TactileCook.Get() != PC)
	{
		return;
	}
	ClearGrill();
	LastServerGrade = Grade;
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	if (!Prisoner)
	{
		return; // the meat was taken when it went on the grill
	}
	const float Healing = Grade >= 2 ? 45.f : (Grade == 1 ? 25.f : 5.f);
	Prisoner->Heal(Healing);
	OutReward = FString::Printf(TEXT("+%d Can"), FMath::RoundToInt(Healing));
	Tell(PC, Grade >= 2 ? TEXT("Nefis oldu! +45 Can") : (Grade == 1 ? TEXT("Yenir. +25 Can") : TEXT("Komur oldu... +5 Can")),
		Grade >= 1 ? ENotifySeverity::Success : ENotifySeverity::Warning);
	SmellAtNight(PC);
}

void ACookingSpot::SmellAtNight(APC_PrisonerController* PC)
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	AAI_GuardPatrol* Guard = Island && Island->CurrentPhase == EDayPhase::Night ? AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 3000.f) : nullptr;
	if (Guard)
	{
		Guard->DirectToLocation(GetActorLocation() + (Guard->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 150.f, 5.f, GetActorLocation());
		Tell(PC, TEXT("Koku yayildi, gardiyan mangala bakmaya geliyor. Uzaklas!"));
	}
}

void ACookingSpot::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished || !CookState.bActive || TactileCook.Get() != PC)
	{
		return;
	}
	ClearGrill(); // stepped back: the meat comes off the grill unfinished and is lost
}

void ACookingSpot::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && CookState.bActive)
	{
		APC_PrisonerController* PC = TactileCook.Get();
		const URYTactileComponent* T = URYTactileComponent::FindFor(PC);
		if (!PC || !T || T->GetActiveStation() != this)
		{
			TactileServerEnded(PC, ERYTactileEndReason::Interrupted);
		}
		else if ((SyncTimer -= DeltaSeconds) <= 0.f)
		{
			SyncTimer = SyncSeconds;
			if (const FRYTaskLogic* Task = T->GetServerTask())
			{
				SyncCook(*Task);
			}
		}
	}
	UpdateCookVisuals(DeltaSeconds);
	if (!CookState.bActive && FlipAnim <= 0.f)
	{
		SetActorTickEnabled(false);
	}
}

void ACookingSpot::OnRep_CookState()
{
	if (CookState.Flips > SeenFlips && CookState.bActive)
	{
		FlipAnim = FlipAnimSeconds;
		++LocalFlipsSeen;
		if (URYTactileFX::ShowsCosmetics(this))
		{
			const FVector At = GetActorTransform().TransformPosition(GrillOffset);
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Steam(6));
			if (!(CookState.Cook && CookState.Cook->IsLocallyControlled())) // the cook hears it from the screen
			{
				URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.9f, 1.15f);
			}
		}
	}
	SeenFlips = CookState.Flips;
	if (CookState.bActive)
	{
		SetActorTickEnabled(true);
	}
	UpdateCookVisuals(0.f);
}

void ACookingSpot::UpdateCookVisuals(float DeltaSeconds)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (!Meat && CookState.bActive)
	{
		// a grate over the flames on two legs from the rim
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		auto Bar = [&](const TCHAR* Name, const FVector& Loc, const FVector& SizeCm)
		{
			UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(this, Name);
			B->SetStaticMesh(Cube);
			B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			B->SetupAttachment(RootComponent);
			B->RegisterComponent();
			B->SetRelativeLocation(Loc);
			B->SetRelativeScale3D(SizeCm / 100.f);
			URYTactileFX::Paint(B, FLinearColor(0.05f, 0.05f, 0.055f), 0.15f); // dull iron, not washed out by the fire light
			return B;
		};
		const float LegH = FMath::Max(4.f, GrillOffset.Z - GrillRimHeight);
		for (int32 i = 0; i < 5; ++i)
		{
			Pan = Bar(*FString::Printf(TEXT("GrillBar%d"), i), GrillOffset + FVector(0.f, -16.f + 8.f * i, -1.f), FVector(46.f, 1.2f, 1.2f));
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
		Meat->SetVisibility(false);
		MeatMid = URYTactileFX::Paint(Meat, MeatRaw, 0.3f); // its own colour reads through the fire light
	}
	if (!Meat)
	{
		return;
	}
	if (!CookState.bActive)
	{
		FlipAnim = 0.f;
	}
	const bool bWasShown = Meat->IsVisible();
	Meat->SetVisibility(CookState.bActive);
	if (Pan)
	{
		Pan->SetVisibility(true);
	}
	if (!CookState.bActive)
	{
		FlipAnim = 0.f;
		return;
	}

	if (!bWasShown)
	{
		ShownDoneness = 0.f;
		ShownLift = 0.f;
		ShownGrate = FVector2D(CookState.GrateU, CookState.GrateV);
	}
	const float P = CookState.Doneness;
	// from above one sees the top side and some of the browned edge
	ShownDoneness = FMath::FInterpTo(ShownDoneness, FMath::Max(CookState.TopDoneness, P * 0.75f), DeltaSeconds, 6.f);
	ShownLift = FMath::FInterpTo(ShownLift, CookState.bHeld ? 7.f : 0.f, DeltaSeconds, 12.f);
	ShownGrate = FMath::Vector2DInterpTo(ShownGrate, FVector2D(CookState.GrateU, CookState.GrateV), DeltaSeconds, 10.f);
	if (MeatMid)
	{
		MeatMid->SetVectorParameterValue(TEXT("Color"), MeatColor(ShownDoneness));
	}

	// the flip: a hop and a half turn
	float Hop = 0.f;
	float Turn = 0.f;
	if (FlipAnim > 0.f)
	{
		FlipAnim = FMath::Max(0.f, FlipAnim - DeltaSeconds);
		const float A = 1.f - FlipAnim / FlipAnimSeconds;
		Hop = 4.f * A * (1.f - A) * 9.f;
		Turn = 180.f * A;
	}
	const float Sizzle = CookState.bHeld ? 0.f : FMath::Sin(GetWorld()->GetTimeSeconds() * 37.f) * 0.25f * FMath::Clamp(P, 0.f, 1.f);
	const FVector MeatAt = GrillOffset + FVector((ShownGrate.X - 0.5f) * 30.f, (ShownGrate.Y - 0.5f) * 24.f, 2.6f);
	Meat->SetRelativeLocation(MeatAt + FVector(0.f, 0.f, ShownLift + Hop + Sizzle));
	Meat->SetRelativeRotation(FRotator(0.f, 20.f, Turn));
	Meat->SetRelativeScale3D(FVector(0.30f, 0.16f, 0.05f) * (1.f - 0.08f * FMath::Clamp(P, 0.f, 1.2f)));

	// smoke and sizzle grow as it cooks, black once it burns; off the grate it only steams a little
	const FVector At = GetActorTransform().TransformPosition(MeatAt + FVector(0.f, 0.f, 1.4f));
	SmokeTimer -= DeltaSeconds;
	if (DeltaSeconds > 0.f && SmokeTimer <= 0.f)
	{
		SmokeTimer = FMath::Clamp(0.55f - 0.3f * P, 0.12f, 0.55f) * (CookState.bHeld ? 2.f : 1.f);
		++LocalSmokePuffs;
		const bool bBurning = P > BurntDoneness && !CookState.bHeld;
		const float Grey = bBurning ? 0.06f : FMath::Lerp(0.75f, 0.35f, FMath::Clamp(P, 0.f, 1.f));
		URYTactileFX::Burst(this, At, FVector::UpVector,
			P < 0.25f || CookState.bHeld ? FRYBurstParams::Steam(3) : FRYBurstParams::Smoke(FLinearColor(Grey, Grey, Grey), bBurning ? 6 : 3), SmokeNiagara);
		if (bBurning && FMath::FRand() < 0.4f)
		{
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Embers(3));
		}
	}
	SizzleTimer -= DeltaSeconds;
	// the cook's own screen has its own sizzle
	if (DeltaSeconds > 0.f && SizzleTimer <= 0.f && !CookState.bHeld && !(CookState.Cook && CookState.Cook->IsLocallyControlled()))
	{
		SizzleTimer = FMath::FRandRange(0.55f, 0.8f);
		URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.25f + 0.5f * FMath::Clamp(P, 0.f, 1.f), FMath::FRandRange(0.9f, 1.1f));
	}
}
