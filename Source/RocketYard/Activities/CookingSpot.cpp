#include "Activities/CookingSpot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/GameStateBase.h"
#include "Core/PC_PrisonerController.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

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
	DOREPLIFETIME(ACookingSpot, CurrentNeedleSpeed);
	DOREPLIFETIME(ACookingSpot, CurrentZoneStart);
	DOREPLIFETIME(ACookingSpot, CurrentZoneWidth);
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

	// G-15: the meat goes on the grill in front of the player (one cook at a time)
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (Tactile)
	{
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
		// the meat goes on the grill now: stepping away later does not give it back
		if (GetPrisoner(Player)->GetStashComponent()->TakeItem(false, FishMeatId, 1) == 0)
		{
			Tell(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
			return;
		}
		const AGameStateBase* GSB = GetWorld()->GetGameState();
		CookState.bActive = true;
		CookState.Cook = GetPrisoner(Player);
		CookState.Side = 0;
		CookState.FirstGrade = 0; // (Flips keeps counting across cooks: a flip is never missed on a client)
		CookState.SideStartServerTime = GSB ? GSB->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
		CookState.Speed = FMath::FRandRange(0.28f, 0.42f);
		CookState.ZoneStart = FMath::FRandRange(0.55f, 0.78f);
		CookState.ZoneWidth = 0.14f;
		CurrentNeedleSpeed = CookState.Speed;
		CurrentZoneStart = CookState.ZoneStart;
		CurrentZoneWidth = CookState.ZoneWidth;
		TactileCook = Player;
		Tactile->ServerBeginSession(this);
		SetActorTickEnabled(true);
		ForceNetUpdate();
		OnRep_CookState();
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	FCookingAttempt Attempt;
	Attempt.StartTime = Now;
	Attempt.NeedleSpeed = FMath::FRandRange(0.28f, 0.42f);
	Attempt.ZoneStart = FMath::FRandRange(0.55f, 0.78f);
	Attempt.ZoneWidth = 0.14f;

	CurrentNeedleSpeed = Attempt.NeedleSpeed;
	CurrentZoneStart = Attempt.ZoneStart;
	CurrentZoneWidth = Attempt.ZoneWidth;
	ActiveAttempts.Add(Player, Attempt);

	Player->Client_OpenMiniGame(this);
}

void ACookingSpot::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!HasAuthority() || !Player || !GetWorld())
	{
		return;
	}

	if (Value < 0)
	{
		ActiveAttempts.Remove(Player);
		return;
	}

	FCookingAttempt Attempt;
	if (!ActiveAttempts.RemoveAndCopyValue(Player, Attempt))
	{
		Player->Client_MiniGameFeedback(TEXT("Pisirme oturumu bulunamadi."), false, true);
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!Prisoner || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->TakeItem(false, FishMeatId, 1) == 0)
	{
		Player->Client_MiniGameFeedback(TEXT("Balik eti kalmamis."), false, true);
		return;
	}

	// Server computes cooking quality purely from elapsed time since session start (client Value is ignored)
	const double Elapsed = FMath::Max(0.0, GetWorld()->GetTimeSeconds() - Attempt.StartTime);
	const float ServerNeedlePos = FMath::Clamp(static_cast<float>(Elapsed) * Attempt.NeedleSpeed, 0.f, 1.f);
	const float ZoneCenter = Attempt.ZoneStart + Attempt.ZoneWidth * 0.5f;
	const bool bPerfect = FMath::Abs(ServerNeedlePos - ZoneCenter) <= Attempt.ZoneWidth * 0.30f;
	const bool bEdible = ServerNeedlePos <= (Attempt.ZoneStart + Attempt.ZoneWidth);

	const float Healing = bPerfect ? 45.f : (bEdible ? 25.f : 5.f);
	const bool bGood = bPerfect || bEdible;
	Prisoner->Heal(Healing);
	Player->Client_MiniGameFeedback(
		bPerfect ? TEXT("Nefis oldu! +45 Can") : (bEdible ? TEXT("Yenir. +25 Can") : TEXT("Komur oldu... +5 Can")),
		bGood, true);

	// After curfew the smell gives the cook away
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	AAI_GuardPatrol* Guard = Island && Island->CurrentPhase == EDayPhase::Night ? AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 3000.f) : nullptr;
	if (Guard)
	{
		Guard->DirectToLocation(GetActorLocation() + (Guard->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 150.f, 5.f, GetActorLocation());
		Tell(Player, TEXT("Koku yayildi, gardiyan mangala bakmaya geliyor. Uzaklas!"));
	}
}

FText ACookingSpot::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Balik Eti Pisir"));
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: cooking on the grill
// ---------------------------------------------------------------------------------------------------------------

namespace
{
	const FLinearColor MeatRaw(0.95f, 0.52f, 0.52f);
	const FLinearColor MeatPale(0.96f, 0.80f, 0.62f);
	const FLinearColor MeatGolden(0.80f, 0.48f, 0.14f);
	const FLinearColor MeatBurnt(0.05f, 0.04f, 0.035f);
	constexpr float FlipAnimSeconds = 0.32f;
}

float ACookingSpot::GetDoneness() const
{
	if (!CookState.bActive || !GetWorld())
	{
		return 0.f;
	}
	const AGameStateBase* GSB = GetWorld()->GetGameState();
	const double Now = GSB ? GSB->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
	return FMath::Max(0.f, static_cast<float>(Now - CookState.SideStartServerTime) * CookState.Speed);
}

uint8 ACookingSpot::GradeOf(float Doneness) const
{
	// the old screen's rule: near the zone's middle = perfect; taken off before the zone ends = edible
	const float Center = CookState.ZoneStart + CookState.ZoneWidth * 0.5f;
	if (FMath::Abs(Doneness - Center) <= CookState.ZoneWidth * 0.30f)
	{
		return 2;
	}
	// still raw (well short of the zone) is not food; past the zone it is coal
	if (Doneness < CookState.ZoneStart * 0.6f)
	{
		return 0;
	}
	return Doneness <= CookState.ZoneStart + CookState.ZoneWidth ? 1 : 0;
}

FText ACookingSpot::TactileHint() const
{
	return FText::FromString(TEXT("[Sol Tik] Altin rengi olunca cevir, sonra tekrar Sol Tik ile al   [E] Birak"));
}

bool ACookingSpot::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const UWorld* World = GetWorld();
	if (!World || !CookState.bActive || (Local && CookState.Cook && CookState.Cook.Get() != Local))
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	// Flips only ever goes up (over every cook on this grill): a change counts as a flip only while the second side is on
	if (HudFlips < 0 || CookState.Flips < HudFlips || CookState.Side == 0)
	{
		HudFlips = CookState.Flips; // first look, or a new cook (its first side)
		if (CookState.Side == 0)
		{
			HudFlipTime = -100.0;
		}
	}
	if (CookState.Flips > HudFlips)
	{
		HudFlips = CookState.Flips;
		HudFlipTime = Now;
	}

	// The bar runs from raw (0) to coal (AutoRemoveDoneness); the perfect band is GradeOf's "near the zone's middle"
	const float Doneness = GetDoneness();
	const float Span = FMath::Max(0.1f, AutoRemoveDoneness);
	const float Center = CookState.ZoneStart + CookState.ZoneWidth * 0.5f;
	const float PerfectMin = Center - CookState.ZoneWidth * 0.30f;
	const float PerfectMax = Center + CookState.ZoneWidth * 0.30f;
	const float ZoneEnd = CookState.ZoneStart + CookState.ZoneWidth;
	const uint8 Grade = GradeOf(Doneness);
	const bool bRaw = Doneness < CookState.ZoneStart * 0.6f;
	const bool bBurnt = Doneness > ZoneEnd;
	const bool bPastPerfect = Grade == 1 && Doneness > PerfectMax;

	ERYTactileHudTone Tone = ERYTactileHudTone::Neutral;
	FText Word = INVTEXT("CIG");
	FText Status = INVTEXT("Cig... bekle");
	if (Grade == 2)
	{
		Tone = ERYTactileHudTone::Good;
		Word = INVTEXT("ALTIN");
		Status = CookState.Side == 0 ? INVTEXT("Mukemmel! Simdi cevir!") : INVTEXT("Mukemmel! Simdi al!");
	}
	else if (bBurnt)
	{
		Tone = ERYTactileHudTone::Bad;
		Word = INVTEXT("YANIK");
		Status = INVTEXT("Yandi! Hemen al!");
	}
	else if (bPastPerfect)
	{
		Tone = ERYTactileHudTone::Warn;
		Word = INVTEXT("KOYU");
		Status = INVTEXT("Dikkat: yaniyor!");
	}
	else if (!bRaw)
	{
		Tone = ERYTactileHudTone::Neutral;
		Word = INVTEXT("PEMBE");
		Status = INVTEXT("Kizariyor...");
	}

	Out.Title = INVTEXT("MANGAL");
	if (CookState.Side == 0)
	{
		Out.Subtitle = INVTEXT("Ilk yuz ateste");
	}
	else
	{
		// grade 0 is raw or burnt alike (GradeOf): "kotu" covers both
		Out.Subtitle = CookState.FirstGrade == 2 ? INVTEXT("Ikinci yuz ateste (ilk yuz: mukemmel)")
			: (CookState.FirstGrade == 1 ? INVTEXT("Ikinci yuz ateste (ilk yuz: yenir)") : INVTEXT("Ikinci yuz ateste (ilk yuz: kotu)"));
	}
	Out.Progress = CookState.Side == 0 ? 0.f : 0.5f;
	Out.ProgressText = CookState.Side == 0 ? INVTEXT("Yuz 1/2") : INVTEXT("Yuz 2/2");

	Out.Meters.Reserve(1);
	Out.Controls.Reserve(2);
	FRYTactileHudMeter& M = Out.Meters.AddDefaulted_GetRef();
	M.Label = INVTEXT("PISME");
	M.Value = FMath::Clamp(Doneness / Span, 0.f, 1.f);
	M.ZoneMin = FMath::Clamp(PerfectMin / Span, 0.f, 1.f);
	M.ZoneMax = FMath::Clamp(PerfectMax / Span, 0.f, 1.f);
	M.Tone = Tone;
	M.ValueText = Word;

	if (Now - HudFlipTime < 0.9)
	{
		Out.Status = INVTEXT("Cevrildi!");
		Out.StatusTone = ERYTactileHudTone::Good;
	}
	else
	{
		Out.Status = Status;
		Out.StatusTone = Tone;
	}
	Out.Controls.Emplace(INVTEXT("LMB"), CookState.Side == 0 ? INVTEXT("Cevir") : INVTEXT("Atesten al"), Grade == 2 || bBurnt);
	Out.Controls.Emplace(INVTEXT("E"), INVTEXT("Birak"), false);
	return true;
}

void ACookingSpot::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!HasAuthority() || !CookState.bActive || !PC || TactileCook.Get() != PC || Action != ERYTactileAction::Press)
	{
		return;
	}
	const uint8 Grade = GradeOf(GetDoneness());
	if (CookState.Side == 0)
	{
		// flip: the other side goes on the fire (a little faster or slower, a new sweet spot)
		const AGameStateBase* GSB = GetWorld()->GetGameState();
		CookState.FirstGrade = Grade;
		CookState.Side = 1;
		++CookState.Flips;
		CookState.SideStartServerTime = GSB ? GSB->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
		CookState.Speed = FMath::FRandRange(0.30f, 0.46f);
		CookState.ZoneStart = FMath::FRandRange(0.50f, 0.72f);
		ForceNetUpdate();
		OnRep_CookState();
		Tell(PC, Grade == 2 ? TEXT("Tam kivaminda cevirdin!") : (Grade == 1 ? TEXT("Cevirdin.") : TEXT("Alt tarafi yandi...")));
		return;
	}
	FinishTactileCook(PC, Grade);
}

void ACookingSpot::FinishTactileCook(APC_PrisonerController* PC, uint8 SecondGrade)
{
	const uint8 First = CookState.FirstGrade;
	CookState.bActive = false;
	CookState.Cook = nullptr;
	ForceNetUpdate();
	OnRep_CookState();
	TactileCook.Reset();
	if (URYTactileComponent* T = URYTactileComponent::FindFor(PC))
	{
		if (T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	if (!PC || !Prisoner)
	{
		return; // the meat was taken when it went on the grill
	}
	const bool bPerfect = First == 2 && SecondGrade == 2;
	const bool bEdible = First >= 1 && SecondGrade >= 1;
	LastServerGrade = bPerfect ? 2 : (bEdible ? 1 : 0);
	Prisoner->Heal(bPerfect ? 45.f : (bEdible ? 25.f : 5.f));
	Tell(PC, bPerfect ? TEXT("Nefis oldu! +45 Can") : (bEdible ? TEXT("Yenir. +25 Can") : TEXT("Komur oldu... +5 Can")),
		bEdible ? ENotifySeverity::Success : ENotifySeverity::Warning);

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
	// stepped back: the meat comes off the grill unfinished (still in the bag)
	CookState.bActive = false;
	CookState.Cook = nullptr;
	TactileCook.Reset();
	ForceNetUpdate();
	OnRep_CookState();
}

void ACookingSpot::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	// G-18: the HUD starts from the grill as it is now (no "flipped" left over from an earlier cook)
	HudFlips = CookState.Flips;
	HudFlipTime = -100.0;
	if (URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr)
	{
		// a spatula in hand
		T->LocalShowHeldProp(nullptr, URYTactileFX::PaintMaterial(), FVector(42.f, 16.f, -17.f), FRotator(-20.f, 8.f, 0.f), FVector(26.f, 7.f, 1.2f));
	}
}

void ACookingSpot::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press && Prisoner && Prisoner->GetTactileComponent())
	{
		Prisoner->GetTactileComponent()->LocalKickProp(0.8f);
	}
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
		else if (GetDoneness() > AutoRemoveDoneness)
		{
			// left on the fire: coal, it comes off by itself
			if (CookState.Side == 0)
			{
				CookState.FirstGrade = 0;
			}
			FinishTactileCook(PC, 0);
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
			URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.9f, 1.15f);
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

	const float P = GetDoneness();
	const float ZoneEnd = CookState.ZoneStart + CookState.ZoneWidth;
	const float Center = CookState.ZoneStart + CookState.ZoneWidth * 0.5f;
	FLinearColor Col;
	// raw pink -> pale -> golden by the time the zone opens (the cue to flip), deeper gold to the zone's end, then coal
	const float PaleAt = CookState.ZoneStart * 0.6f;
	if (P < PaleAt)
	{
		Col = FLinearColor::LerpUsingHSV(MeatRaw, MeatPale, FMath::Clamp(P / FMath::Max(0.05f, PaleAt), 0.f, 1.f));
	}
	else if (P < CookState.ZoneStart)
	{
		Col = FMath::Lerp(MeatPale, MeatGolden, FMath::Clamp((P - PaleAt) / FMath::Max(0.01f, CookState.ZoneStart - PaleAt), 0.f, 1.f));
	}
	else if (P < Center)
	{
		Col = MeatGolden;
	}
	else if (P < ZoneEnd)
	{
		Col = FMath::Lerp(MeatGolden, MeatGolden * 0.7f, FMath::Clamp((P - Center) / (ZoneEnd - Center), 0.f, 1.f));
	}
	else
	{
		Col = FMath::Lerp(MeatGolden * 0.7f, MeatBurnt, FMath::Clamp((P - ZoneEnd) / 0.25f, 0.f, 1.f));
	}
	if (MeatMid)
	{
		MeatMid->SetVectorParameterValue(TEXT("Color"), Col);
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
	const float Sizzle = FMath::Sin(GetWorld()->GetTimeSeconds() * 37.f) * 0.25f * FMath::Clamp(P, 0.f, 1.f);
	Meat->SetRelativeLocation(GrillOffset + FVector(0.f, 0.f, 2.6f + Hop + Sizzle));
	Meat->SetRelativeRotation(FRotator(0.f, 20.f, Turn));
	Meat->SetRelativeScale3D(FVector(0.30f, 0.16f, 0.05f) * (1.f - 0.08f * FMath::Clamp(P, 0.f, 1.2f)));

	// smoke and sizzle grow as it cooks, black once it burns
	const FVector At = GetActorTransform().TransformPosition(GrillOffset + FVector(0.f, 0.f, 4.f));
	SmokeTimer -= DeltaSeconds;
	if (DeltaSeconds > 0.f && SmokeTimer <= 0.f)
	{
		SmokeTimer = FMath::Clamp(0.55f - 0.35f * P, 0.12f, 0.55f);
		++LocalSmokePuffs;
		const bool bBurning = P > ZoneEnd;
		const float Grey = bBurning ? 0.06f : FMath::Lerp(0.75f, 0.35f, FMath::Clamp(P, 0.f, 1.f));
		URYTactileFX::Burst(this, At, FVector::UpVector,
			P < 0.25f ? FRYBurstParams::Steam(3) : FRYBurstParams::Smoke(FLinearColor(Grey, Grey, Grey), bBurning ? 6 : 3), SmokeNiagara);
		if (bBurning && FMath::FRand() < 0.4f)
		{
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Embers(3));
		}
	}
	SizzleTimer -= DeltaSeconds;
	if (DeltaSeconds > 0.f && SizzleTimer <= 0.f)
	{
		SizzleTimer = FMath::FRandRange(0.55f, 0.8f);
		URYTactileFX::Sound(this, SizzleSound, ERYProcSfx::Sizzle, At, 0.25f + 0.5f * FMath::Clamp(P, 0.f, 1.f), FMath::FRandRange(0.9f, 1.1f));
	}
}
