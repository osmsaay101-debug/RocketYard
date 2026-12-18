#include "Cave/CaveWorkNode.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/RYRockChips.h"

ACaveWorkNode::ACaveWorkNode()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	static ConstructorHelpers::FObjectFinder<USoundBase> PickHit(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	if (PickHit.Succeeded())
	{
		StrikeSound = PickHit.Object;
	}
	JobType = EWorkJobType::Mining;
	NormalDrop.ItemId = FName(TEXT("Stone"));
	NormalDrop.DisplayName = FText::FromString(TEXT("Tas"));
	NormalDrop.Category = EItemCategory::LegalQuota;
	NormalDrop.QuotaValue = 2;
	NormalDrop.Quantity = 1;

	FInventoryItemData Diamond;
	Diamond.ItemId = FName(TEXT("Diamond"));
	Diamond.DisplayName = FText::FromString(TEXT("Kacak Elmas"));
	Diamond.Category = EItemCategory::Contraband;
	Diamond.BaseValue = 500;
	Diamond.QuotaValue = 5;
	Diamond.Quantity = 1;
	ContrabandDrops.Add(Diamond);
}

void ACaveWorkNode::BeginPlay()
{
	Super::BeginPlay();

	if (StationMesh)
	{
		BaseMeshScale = StationMesh->GetRelativeScale3D();
	}

	if (VeinMode == ECaveVeinMode::PrecisionDiamond && RespawnCooldownSeconds < 24.f)
	{
		RespawnCooldownSeconds = 28.f;
	}

	ApplyVeinVisuals();
}

void ACaveWorkNode::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveWorkNode, bIsDepleted);
	DOREPLIFETIME(ACaveWorkNode, bIsBeingMined);
	DOREPLIFETIME(ACaveWorkNode, CooldownEndServerTime);
	DOREPLIFETIME(ACaveWorkNode, DigState);
}

double ACaveWorkNode::GetCurrentWorldTime() const
{
	if (const UWorld* World = GetWorld())
	{
		if (const AGameStateBase* GS = World->GetGameState())
		{
			return GS->GetServerWorldTimeSeconds();
		}
		return World->GetTimeSeconds();
	}
	return 0.0;
}

void ACaveWorkNode::RefreshStaleLock()
{
	if (!bIsBeingMined)
	{
		return;
	}

	const double Now = GetCurrentWorldTime();
	if (!ActiveMiner.IsValid() || (Now - MineSessionStartTime) > 25.0)
	{
		CancelMiningSession(ActiveMiner.Get()); // also lets a stale miner out of the rock session
		ActiveMiner.Reset();
		bIsBeingMined = false;
	}
}

bool ACaveWorkNode::IsActiveMiner(const AController* Controller) const
{
	return bIsBeingMined && Controller && ActiveMiner.Get() == Controller;
}

void ACaveWorkNode::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Interactor);
	if (!PC)
	{
		return;
	}

	const APawn* InteractorPawn = Interactor->GetPawn();
	if (!InteractorPawn || FVector::DistSquared(InteractorPawn->GetActorLocation(), GetActorLocation()) > FMath::Square(MaxMineDistance))
	{
		return;
	}

	RefreshStaleLock();

	const double Now = GetCurrentWorldTime();
	if (bIsDepleted && Now < CooldownEndServerTime)
	{
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(static_cast<float>(CooldownEndServerTime - Now)));
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Bu damar tukendi! (%d sn sonra yenilenecek)"), SecLeft)), ENotifySeverity::Warning);
		return;
	}

	if (bIsDepleted && Now >= CooldownEndServerTime)
	{
		bIsDepleted = false;
		ApplyVeinVisuals();
	}

	if (bIsBeingMined && ActiveMiner.Get() == Interactor && DigState.bActive)
	{
		return; // G-15: already digging here; a second [E] must not reset the misses or the clock
	}
	if (bIsBeingMined && ActiveMiner.Get() != Interactor)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Baska bir mahkum su an bu damari kaziyor!")), ENotifySeverity::Warning);
		return;
	}

	ActiveMiner = Interactor;
	bIsBeingMined = true;
	MineSessionStartTime = Now;
	ActiveSessionId = RocketYardSessions::AllocateSessionId();
	WeakHits = WeakMisses = WeakSpotIndex = 0;
	WeakSpotStart = Now;
	bWeakSpotReady = false;

	BeginTactileDig(Interactor);
}

FBox2D ACaveWorkNode::GetWeakSpotRect(int32 SessionId, int32 SpotIndex, int32 HitsSoFar)
{
	// Progressive difficulty: the crack shrinks with every hit
	const float SpotW = FMath::Max(74.f, 110.f - HitsSoFar * 11.f);
	const float SpotH = FMath::Max(38.f, 52.f - HitsSoFar * 4.f);
	const float MaxX = FMath::Max(40.f, RockAreaWidth - 20.f - SpotW);
	const float MaxY = FMath::Max(40.f, RockAreaHeight - 16.f - SpotH);
	FRandomStream Rng(static_cast<int32>(HashCombine(GetTypeHash(SessionId), GetTypeHash(SpotIndex * 7919 + 13))));
	const FVector2D Pos(Rng.FRandRange(18.f, MaxX), Rng.FRandRange(14.f, MaxY));
	return FBox2D(Pos, Pos + FVector2D(SpotW, SpotH));
}

void ACaveWorkNode::GetWeakSpotRectFor(int32 SessionId, int32 SpotIndex, int32 HitsSoFar, FVector2D& OutMin, FVector2D& OutMax)
{
	const FBox2D Rect = GetWeakSpotRect(SessionId, SpotIndex, HitsSoFar);
	OutMin = Rect.Min;
	OutMax = Rect.Max;
}

float ACaveWorkNode::GetWeakSpotTimeLimit(int32 HitsSoFar) const
{
	return FMath::Max(1.45f, WeakSpotTimePerSpot - HitsSoFar * 0.22f);
}

void ACaveWorkNode::ApplyWeakSpotTimeouts(double Now)
{
	// Spots the client let run out count as misses even if it never says so
	while (bWeakSpotReady && WeakMisses < WeakSpotMaxMisses
		&& Now > WeakSpotStart + GetWeakSpotTimeLimit(WeakHits) + WeakSpotTimeGrace)
	{
		WeakSpotStart += GetWeakSpotTimeLimit(WeakHits);
		++WeakMisses;
		++WeakSpotIndex;
	}
}

bool ACaveWorkNode::HandleWeakSpotClick(AController* Miner, int32 SessionId, FVector2D ClickPos, bool& bOutEnded, float HitMarginUnits)
{
	bOutEnded = false;
	if (!HasAuthority() || !IsActiveMiner(Miner) || SessionId <= 0 || SessionId != ActiveSessionId || VeinMode != ECaveVeinMode::WeakSpotCrack)
	{
		return false;
	}
	const double Now = GetCurrentWorldTime();
	if (ClickPos.X == ClickReady)
	{
		if (!bWeakSpotReady)
		{
			bWeakSpotReady = true;
			WeakSpotStart = Now;
		}
		return false;
	}
	if (!bWeakSpotReady)
	{
		bWeakSpotReady = true;
		WeakSpotStart = Now;
	}
	ApplyWeakSpotTimeouts(Now);
	if (WeakMisses < WeakSpotMaxMisses && WeakHits < WeakSpotRequiredHits)
	{
		if (ClickPos.X == ClickTimedOut)
		{
			// The client saw the spot run out (the server may not have yet): a miss, next spot
			++WeakMisses;
			++WeakSpotIndex;
			WeakSpotStart = Now;
		}
		else if (GetWeakSpotRect(SessionId, WeakSpotIndex, WeakHits).ExpandBy(FMath::Max(0.f, HitMarginUnits)).IsInside(ClickPos))
		{
			++WeakHits;
			++WeakSpotIndex;
			WeakSpotStart = Now;
		}
		else
		{
			++WeakMisses; // bare rock: the spot stays where it is
		}
	}
	bOutEnded = WeakHits >= WeakSpotRequiredHits || WeakMisses >= WeakSpotMaxMisses;
	return bOutEnded && WeakHits >= WeakSpotRequiredHits;
}

void ACaveWorkNode::FinishMiningSession(AController* Interactor, bool bDepleteNode)
{
	if (!HasAuthority())
	{
		return;
	}

	if (Interactor && ActiveMiner.IsValid() && ActiveMiner.Get() != Interactor)
	{
		return;
	}

	ActiveMiner.Reset();
	ActiveSessionId = 0;
	bIsBeingMined = false;
	if (DigState.bActive)
	{
		DigState.bActive = false;
		SyncDigState(true);
	}

	if (bDepleteNode)
	{
		bIsDepleted = true;
		CooldownEndServerTime = GetCurrentWorldTime() + static_cast<double>(RespawnCooldownSeconds);
		ApplyVeinVisuals();

		if (UWorld* World = GetWorld())
		{
			World->GetTimerManager().ClearTimer(RespawnTimerHandle);
			World->GetTimerManager().SetTimer(
				RespawnTimerHandle,
				this,
				&ACaveWorkNode::HandleRespawnTimer,
				FMath::Max(1.f, RespawnCooldownSeconds),
				false);
		}
	}
}

void ACaveWorkNode::CancelMiningSession(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	if (!Interactor || ActiveMiner.Get() == Interactor)
	{
		AController* Old = ActiveMiner.Get();
		ActiveMiner.Reset();
		bIsBeingMined = false;
		if (DigState.bActive)
		{
			DigState.bActive = false;
			SyncDigState(true);
			// the player still stands in the rock session: let them go
			if (URYTactileComponent* T = URYTactileComponent::FindFor(Old))
			{
				if (T->GetActiveStation() == this)
				{
					T->ServerEndSession(ERYTactileEndReason::Interrupted);
				}
			}
		}
	}
}

void ACaveWorkNode::HandleRespawnTimer()
{
	if (!HasAuthority())
	{
		return;
	}

	bIsDepleted = false;
	CooldownEndServerTime = 0.0;
	ApplyVeinVisuals();
}

void ACaveWorkNode::OnRep_VeinState()
{
	ApplyVeinVisuals();
}

void ACaveWorkNode::ApplyVeinVisuals()
{
	if (!StationMesh)
	{
		return;
	}

	const FVector TargetScale = bIsDepleted ? (BaseMeshScale * 0.62f) : BaseMeshScale;
	StationMesh->SetRelativeScale3D(TargetScale);
}

FText ACaveWorkNode::GetInteractPrompt_Implementation() const
{
	if (bIsDepleted)
	{
		const double Now = GetCurrentWorldTime();
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(static_cast<float>(CooldownEndServerTime - Now)));
		return FText::FromString(FString::Printf(TEXT("Damar yenileniyor... (%d sn)"), SecLeft));
	}

	if (bIsBeingMined)
	{
		return FText::FromString(TEXT("Baska bir mahkum kaziyor..."));
	}

	return VeinMode == ECaveVeinMode::PrecisionDiamond
		? FText::FromString(TEXT("[E] Hassas Elmas Damarini Sok"))
		: FText::FromString(TEXT("[E] Catlak Damari Kaz"));
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: the dig on the rock
// ---------------------------------------------------------------------------------------------------------------

namespace
{
	const FLinearColor RockChipColor(0.34f, 0.30f, 0.26f);
	const FLinearColor CrackHot(1.f, 0.62f, 0.12f);
	const FLinearColor CrackCold(1.f, 0.12f, 0.04f);
	const FLinearColor LockGlow(0.25f, 0.85f, 1.f);
	const FLinearColor LockDull(0.42f, 0.36f, 0.30f);
	constexpr float LockDullGlow = 0.22f;
	constexpr float AreaW = ACaveWorkNode::RockAreaWidth;
	constexpr float AreaH = ACaveWorkNode::RockAreaHeight;
	constexpr int32 LockStoneCount = 4;
	constexpr float StrikeContactDelay = 0.16f; // the blow lands a moment after the click (the swing)

	/** Scale that gives a mesh the wanted size in cm (engine shapes are 100 cm; art meshes have their own size) */
	FVector SizeToScale(const UStaticMeshComponent* C, const FVector& WantCm)
	{
		const UStaticMesh* M = C ? C->GetStaticMesh() : nullptr;
		const FVector Size = M ? M->GetBounds().BoxExtent * 2.f : FVector(100.f);
		return WantCm / Size.ComponentMax(FVector(0.1f));
	}
}

void ACaveWorkNode::BeginTactileDig(AController* Interactor)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Interactor);
	APawn* Pawn = Interactor ? Interactor->GetPawn() : nullptr;
	if (!Tactile || !Pawn)
	{
		CancelMiningSession(Interactor); // no prisoner to dig with: nothing starts (the old screen stays closed)
		return;
	}

	// The pickaxe in hand, pick side forward
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Pawn))
	{
		if (UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent())
		{
			if (Tools->GetEquippedToolSlot() != 1)
			{
				Tools->Server_EquipToolSlot(1);
			}
			if (Tools->IsPickAxeInAxeMode())
			{
				Tools->Server_FlipPickAxeMode();
			}
		}
	}

	const double Now = GetCurrentWorldTime();
	SetupDigFace(Pawn);
	DigState.bActive = true;
	DigState.SessionId = ActiveSessionId;
	DigState.SpotIndex = 0;
	DigState.Hits = 0;
	DigState.Misses = 0;
	DigState.SpotStartServerTime = Now + TactileStartGrace;
	DigState.SessionStartServerTime = Now;
	DigState.bDiamond = VeinMode == ECaveVeinMode::PrecisionDiamond;
	DigState.SpotTimeLimit = GetWeakSpotTimeLimit(0);
	DigState.LockOrder.Reset();
	if (VeinMode == ECaveVeinMode::PrecisionDiamond)
	{
		TArray<uint8> Order = {0, 1, 2, 3};
		FRandomStream Rng(ActiveSessionId * 31 + 7);
		for (int32 i = Order.Num() - 1; i > 0; --i)
		{
			Order.Swap(i, Rng.RandRange(0, i));
		}
		DigState.LockOrder = Order;
	}
	// the F5-07 judge: the first crack is up once the grace is over
	bWeakSpotReady = true;
	WeakSpotStart = Now + TactileStartGrace;
	LastTactileBlowTime = -1.0;
	TactileBlows = TactileIgnoredBlows = 0;

	Tactile->ServerBeginSession(this);
	SetActorTickEnabled(true);
	SyncDigState(true);
}

void ACaveWorkNode::SetupDigFace(const APawn* Miner)
{
	FBox Box = StationMesh ? StationMesh->Bounds.GetBox() : GetComponentsBoundingBox();
	if (!Box.IsValid)
	{
		Box = FBox(GetActorLocation() - FVector(60.f), GetActorLocation() + FVector(60.f));
	}
	const FVector Center = Box.GetCenter();
	const FVector Eye = Miner ? Miner->GetPawnViewLocation() : Center + GetActorForwardVector() * 200.f;
	FVector ToRock = Center - Eye;
	ToRock.Z = 0.f;
	if (!ToRock.Normalize())
	{
		ToRock = -GetActorForwardVector();
		ToRock.Z = 0.f;
		if (!ToRock.Normalize())
		{
			ToRock = FVector::ForwardVector;
		}
	}
	DigState.FaceNormal = -ToRock;
	DigState.FaceUp = FVector::UpVector;
	DigState.FaceRight = FVector::CrossProduct(FVector::UpVector, ToRock).GetSafeNormal();

	const float Radius2D = FMath::Max(20.f, FVector2D(Box.GetExtent().X, Box.GetExtent().Y).Size());
	// The face sits where the player's look meets the rock (at the rock's middle height, or eye height on a tall wall)
	FVector Target = Center;
	Target.Z = FMath::Clamp(Eye.Z - 25.f, Box.Min.Z + 25.f, Box.Max.Z - 15.f);
	FVector FacePoint = Target + DigState.FaceNormal * Radius2D * 0.55f;
	if (StationMesh)
	{
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveDigFace), true);
		const FVector Start = Target + DigState.FaceNormal * (Radius2D + 150.f);
		if (StationMesh->LineTraceComponent(Hit, Start, Target, Params))
		{
			FacePoint = Hit.ImpactPoint;
		}
	}
	DigState.FaceCenter = FacePoint + DigState.FaceNormal * 1.5f;

	const float FaceWidth = FMath::Clamp(Radius2D * 1.5f, 100.f, 160.f);
	DigState.Scale = FaceWidth / AreaW;
	DigState.RingRadius = FMath::Clamp(Radius2D * 0.45f, 16.f, 34.f);
}

FVector2D ACaveWorkNode::FaceToArea(const FVector& WorldPoint) const
{
	const FVector D = WorldPoint - DigState.FaceCenter;
	const float S = FMath::Max(0.01f, DigState.Scale);
	return FVector2D(AreaW * 0.5f + FVector::DotProduct(D, DigState.FaceRight) / S,
		AreaH * 0.5f - FVector::DotProduct(D, DigState.FaceUp) / S);
}

FVector ACaveWorkNode::AreaToFace(const FVector2D& AreaPoint) const
{
	const float S = DigState.Scale;
	return DigState.FaceCenter + DigState.FaceRight * ((AreaPoint.X - AreaW * 0.5f) * S)
		- DigState.FaceUp * ((AreaPoint.Y - AreaH * 0.5f) * S);
}

FVector ACaveWorkNode::StickToRock(const FVector& FacePoint, FVector* OutNormal) const
{
	if (OutNormal)
	{
		*OutNormal = DigState.FaceNormal;
	}
	if (!StationMesh)
	{
		return FacePoint;
	}
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveDigStick), true);
	if (StationMesh->LineTraceComponent(Hit, FacePoint + DigState.FaceNormal * 60.f, FacePoint - DigState.FaceNormal * 90.f, Params))
	{
		if (OutNormal)
		{
			*OutNormal = Hit.ImpactNormal;
		}
		return Hit.ImpactPoint + Hit.ImpactNormal * 0.8f;
	}
	return FacePoint;
}

FVector ACaveWorkNode::GetWeakSpotWorldCenter() const
{
	const FBox2D R = GetWeakSpotRect(DigState.SessionId, DigState.SpotIndex, DigState.Hits);
	return StickToRock(AreaToFace(R.GetCenter()));
}

FVector ACaveWorkNode::GetDiamondPartWorld(int32 StoneIndex) const
{
	if (StoneIndex < 0)
	{
		return DigState.FaceCenter;
	}
	const float A = FMath::DegreesToRadians(45.f + 90.f * StoneIndex);
	return DigState.FaceCenter + DigState.FaceRight * (FMath::Cos(A) * DigState.RingRadius) + DigState.FaceUp * (FMath::Sin(A) * DigState.RingRadius);
}

int32 ACaveWorkNode::GetNextLockStone() const
{
	return DigState.LockOrder.IsValidIndex(DigState.Hits) ? DigState.LockOrder[DigState.Hits] : -1;
}

void ACaveWorkNode::SyncDigState(bool bForce)
{
	if (!HasAuthority())
	{
		return;
	}
	if (VeinMode == ECaveVeinMode::WeakSpotCrack)
	{
		const bool bChanged = DigState.Hits != WeakHits || DigState.Misses != WeakMisses || DigState.SpotIndex != WeakSpotIndex;
		DigState.Hits = WeakHits;
		DigState.Misses = WeakMisses;
		DigState.SpotIndex = WeakSpotIndex;
		DigState.SpotStartServerTime = WeakSpotStart;
		DigState.SpotTimeLimit = GetWeakSpotTimeLimit(WeakHits);
		bForce |= bChanged;
	}
	if (bForce)
	{
		ForceNetUpdate();
		OnRep_DigState(); // the host gets no OnRep
	}
}

FText ACaveWorkNode::TactileHint() const
{
	return VeinMode == ECaveVeinMode::PrecisionDiamond
		? FText::FromString(TEXT("[Sol Tik] Parlayan kilit tasini kir (sirayla), elmasa vurma!   [E] Birak"))
		: FText::FromString(TEXT("[Sol Tik] Kazmayla parlayan catlaga vur, sonmeden!   [E] Birak"));
}

bool ACaveWorkNode::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	if (!DigState.bActive)
	{
		return false;
	}
	const double Now = GetCurrentWorldTime();
	if (HudSession != DigState.SessionId)
	{
		HudSession = DigState.SessionId;
		HudHits = DigState.Hits;
		HudMisses = DigState.Misses;
		HudHitTime = HudMissTime = -100.0;
	}
	if (DigState.Hits > HudHits) { HudHitTime = Now; }
	if (DigState.Misses > HudMisses) { HudMissTime = Now; }
	HudHits = DigState.Hits;
	HudMisses = DigState.Misses;
	const bool bJustHit = Now - HudHitTime < 0.9;
	const bool bJustMissed = Now - HudMissTime < 0.9;

	auto AddMeter = [&Out](const TCHAR* Label, float Value, ERYTactileHudTone Tone, float ZoneMin, float ZoneMax, const FString& ValueText)
	{
		FRYTactileHudMeter& M = Out.Meters.AddDefaulted_GetRef();
		M.Label = FText::FromString(Label);
		M.Value = FMath::Clamp(Value, 0.f, 1.f);
		M.ZoneMin = ZoneMin;
		M.ZoneMax = ZoneMax;
		M.Tone = Tone;
		M.ValueText = FText::FromString(ValueText);
	};
	auto SetStatus = [&Out](const TCHAR* S, ERYTactileHudTone Tone)
	{
		Out.Status = FText::FromString(S);
		Out.StatusTone = Tone;
	};
	auto MissTone = [](int32 Misses, int32 Max)
	{
		return Misses <= 0 ? ERYTactileHudTone::Good : (Misses >= Max - 1 ? ERYTactileHudTone::Bad : ERYTactileHudTone::Warn);
	};

	if (DigState.bDiamond)
	{
		const int32 Stones = FMath::Max(1, DigState.LockOrder.Num());
		const int32 Broken = FMath::Clamp(DigState.Hits, 0, Stones);
		constexpr int32 MaxCracks = 3; // the dig ends at 3 misses (HandleTactileBlow)
		const int32 Cracks = FMath::Clamp(DigState.Misses, 0, MaxCracks);
		Out.Title = FText::FromString(TEXT("MAGARA - ELMAS"));
		Out.Subtitle = FText::FromString(TEXT("Kilit taslarini sirayla kir, elmasa dokunma"));
		Out.Progress = static_cast<float>(Broken) / Stones;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d kilit tasi kaldi"), Stones - Broken));
		AddMeter(TEXT("KILIT TASLARI"), Out.Progress, ERYTactileHudTone::Good, -1.f, -1.f, FString::Printf(TEXT("%d/%d"), Broken, Stones));
		AddMeter(TEXT("ELMAS CATLAGI"), static_cast<float>(Cracks) / MaxCracks, MissTone(Cracks, MaxCracks), -1.f, -1.f, FString::Printf(TEXT("%d/%d"), Cracks, MaxCracks));
		if (bJustMissed)
		{
			SetStatus(TEXT("Yanlis vurus! Elmas catliyor"), ERYTactileHudTone::Bad);
		}
		else if (bJustHit)
		{
			SetStatus(Broken >= Stones ? TEXT("Elmas serbest!") : TEXT("Tas dustu!"), ERYTactileHudTone::Good);
		}
		else if (Cracks >= MaxCracks - 1)
		{
			SetStatus(TEXT("Dikkat: son sans!"), ERYTactileHudTone::Warn);
		}
		else
		{
			SetStatus(TEXT("Parlayan kilit tasina vur"), ERYTactileHudTone::Neutral);
		}
		Out.Controls.Emplace(FText::FromString(TEXT("LMB")), FText::FromString(TEXT("Keskiyle vur")), true);
		Out.Controls.Emplace(FText::FromString(TEXT("Mouse")), FText::FromString(TEXT("Parlayan tasa nisan al")), false);
	}
	else
	{
		const int32 Need = FMath::Max(1, WeakSpotRequiredHits);
		const int32 MaxMiss = FMath::Max(1, WeakSpotMaxMisses);
		const int32 Hits = FMath::Clamp(DigState.Hits, 0, Need);
		const int32 Misses = FMath::Clamp(DigState.Misses, 0, MaxMiss);
		const bool bWaiting = Now < DigState.SpotStartServerTime;
		const float Elapsed = static_cast<float>(Now - DigState.SpotStartServerTime);
		const float Left = bWaiting ? 1.f : (DigState.SpotTimeLimit > 0.f ? FMath::Clamp(1.f - Elapsed / DigState.SpotTimeLimit, 0.f, 1.f) : 1.f);
		Out.Title = FText::FromString(TEXT("MAGARA - ZAYIF NOKTA"));
		Out.Subtitle = FText::FromString(TEXT("Catlak sonmeden kazmayla vur"));
		Out.Progress = static_cast<float>(Hits) / Need;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d/%d isabet"), Hits, Need));
		AddMeter(TEXT("CATLAK"), Left, Left > 0.5f ? ERYTactileHudTone::Good : (Left > 0.25f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Bad), -1.f, -1.f,
			FString::Printf(TEXT("%.1f sn"), FMath::Max(0.f, DigState.SpotTimeLimit * Left)));
		AddMeter(TEXT("ISKA"), static_cast<float>(Misses) / MaxMiss, MissTone(Misses, MaxMiss), -1.f, -1.f, FString::Printf(TEXT("%d/%d"), Misses, MaxMiss));
		if (bWaiting)
		{
			SetStatus(TEXT("Kayaya bak, hazirlan..."), ERYTactileHudTone::Neutral);
		}
		else if (bJustMissed)
		{
			SetStatus(TEXT("Iska! Catlak kacti"), ERYTactileHudTone::Bad);
		}
		else if (bJustHit)
		{
			SetStatus(Hits >= Need ? TEXT("Damar acildi!") : TEXT("Tam isabet!"), ERYTactileHudTone::Good);
		}
		else if (Left < 0.3f)
		{
			SetStatus(TEXT("Catlak sonuyor! Vur!"), ERYTactileHudTone::Warn);
		}
		else
		{
			SetStatus(TEXT("Parlayan catlaga vur"), ERYTactileHudTone::Neutral);
		}
		Out.Controls.Emplace(FText::FromString(TEXT("LMB")), FText::FromString(TEXT("Kazmayla vur")), !bWaiting);
		Out.Controls.Emplace(FText::FromString(TEXT("Mouse")), FText::FromString(TEXT("Catlaga nisan al")), false);
	}
	Out.Controls.Emplace(FText::FromString(TEXT("E")), FText::FromString(TEXT("Birak")), false);
	return true;
}

void ACaveWorkNode::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press && Prisoner)
	{
		if (DigState.bDiamond)
		{
			// the diamond is freed with a chisel: a short hammer tap drives it in
			if (URYTactileComponent* T = URYTactileComponent::FindFor(Prisoner))
			{
				T->LocalKickProp(0.9f);
			}
			++LocalChiselBlows;
		}
		else if (UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent())
		{
			Tools->PlayTactileSwing(); // the pickaxe swings at once on the miner's screen
		}
	}
}

void ACaveWorkNode::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	// the diamond's state can arrive after the session opens: the chisel comes up once it does
	if (!Prisoner || !DigState.bActive || !DigState.bDiamond)
	{
		return;
	}
	URYTactileComponent* T = URYTactileComponent::FindFor(Prisoner);
	if (T && !T->IsHoldingProp())
	{
		T->LocalShowHeldProp(ChiselMesh, ChiselMesh ? nullptr : URYTactileFX::PaintMaterial(),
			FVector(40.f, 14.f, -15.f), FRotator(-55.f, -8.f, 0.f), FVector(1.6f, 1.6f, 20.f));
	}
}

void ACaveWorkNode::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!HasAuthority() || !DigState.bActive || !IsActiveMiner(PC))
	{
		return;
	}
	if (Action == ERYTactileAction::Press)
	{
		HandleTactileBlow(PC, Aim);
	}
}

void ACaveWorkNode::HandleTactileBlow(APC_PrisonerController* PC, const FRYTactileAim& Aim)
{
	const double Now = GetCurrentWorldTime();
	if (Now < DigState.SessionStartServerTime + TactileStartGrace)
	{
		++TactileIgnoredBlows; // still settling in front of the rock
		return;
	}
	// How often: one blow per swing
	if (LastTactileBlowTime >= 0.0 && Now - LastTactileBlowTime < TactileSwingInterval)
	{
		++TactileIgnoredBlows;
		return;
	}
	LastTactileBlowTime = Now;
	++TactileBlows;

	APawn* Pawn = PC->GetPawn();
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Pawn))
	{
		if (UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent())
		{
			Tools->Multicast_PlayToolSwing(true); // the others see the body swing
		}
	}

	// Where the blow lands: the server's own view ray on the rock (on the face plane where it misses the mesh)
	FVector P = Aim.ViewLoc + Aim.ViewDir * 120.f;
	bool bOnRock = false;
	if (StationMesh)
	{
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveDigBlow), true);
		if (StationMesh->LineTraceComponent(Hit, Aim.ViewLoc, Aim.ViewLoc + Aim.ViewDir * (MaxMineDistance + 200.f), Params))
		{
			P = Hit.ImpactPoint;
			bOnRock = true;
		}
	}
	FVector OnPlane = P;
	const bool bOnPlane = Aim.HitPlane(DigState.FaceCenter, DigState.FaceNormal, OnPlane)
		&& FVector::DotProduct(OnPlane - Aim.ViewLoc, Aim.ViewDir) > 0.f;
	if (!bOnRock && bOnPlane)
	{
		P = OnPlane;
	}
	// onto the face along its normal: the same mapping the client uses to draw the marks
	const FVector OnFace = P - DigState.FaceNormal * FVector::DotProduct(P - DigState.FaceCenter, DigState.FaceNormal);
	FVector Normal;
	const FVector FxLoc = StickToRock(OnFace, &Normal);
	const FVector2D Area = FaceToArea(OnFace);
	const bool bNearFace = (bOnRock || bOnPlane) && Area.X > -60.f && Area.X < AreaW + 60.f && Area.Y > -60.f && Area.Y < AreaH + 60.f;

	if (VeinMode == ECaveVeinMode::WeakSpotCrack)
	{
		if (!bNearFace)
		{
			Multicast_StrikeFx(FxLoc, Normal, 1, 0, Pawn); // a swing at nothing: no count
			return;
		}
		FVector2D Click = Area;
		if (Click.X == ClickTimedOut || Click.X == ClickReady)
		{
			Click.X += 0.01f;
		}
		const int32 HitsBefore = WeakHits;
		bool bEnded = false;
		HandleWeakSpotClick(PC, ActiveSessionId, Click, bEnded, TactileHitMargin / FMath::Max(0.01f, DigState.Scale));
		const bool bHit = WeakHits > HitsBefore;
		SyncDigState();
		Multicast_StrikeFx(FxLoc, Normal, bHit ? 0 : 1, static_cast<uint8>(WeakHits), Pawn);
		if (bEnded)
		{
			EndTactileDig(PC, true);
		}
		return;
	}

	// Diamond: the next lock stone, the diamond itself, or a wrong stone
	if (!bNearFace)
	{
		Multicast_StrikeFx(FxLoc, Normal, 1, 0, Pawn);
		return;
	}
	const int32 Next = GetNextLockStone();
	uint8 Kind = 1;
	if (Next >= 0 && FVector::Dist(OnFace, GetDiamondPartWorld(Next)) <= LockStoneHitRadius)
	{
		++DigState.Hits;
		Kind = 3;
	}
	else if (FVector::Dist(OnFace, DigState.FaceCenter) <= FMath::Min(DiamondHitRadius, DigState.RingRadius * 0.55f))
	{
		++DigState.Misses;
		Kind = 2;
	}
	else
	{
		for (int32 i = DigState.Hits + 1; i < DigState.LockOrder.Num(); ++i)
		{
			if (FVector::Dist(OnFace, GetDiamondPartWorld(DigState.LockOrder[i])) <= LockStoneHitRadius)
			{
				++DigState.Misses;
				Kind = 4;
				break;
			}
		}
	}
	SyncDigState(true);
	Multicast_StrikeFx(FxLoc, Normal, Kind, static_cast<uint8>(Kind == 3 ? DigState.Hits : DigState.Misses), Pawn);
	if (DigState.Hits >= LockStoneCount || DigState.Misses >= 3)
	{
		EndTactileDig(PC, true);
	}
}

void ACaveWorkNode::EndTactileDig(APC_PrisonerController* PC, bool bResolve)
{
	if (!HasAuthority())
	{
		return;
	}
	const bool bWeak = VeinMode == ECaveVeinMode::WeakSpotCrack;
	const int32 Hits = bWeak ? WeakHits : DigState.Hits;
	const int32 Misses = bWeak ? WeakMisses : DigState.Misses;
	DigState.bActive = false;
	SyncDigState(true);
	SetActorTickEnabled(false);

	if (URYTactileComponent* T = URYTactileComponent::FindFor(PC))
	{
		if (T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
	APC_PrisonerController_K2* PCK = Cast<APC_PrisonerController_K2>(PC);
	if (bResolve && PCK)
	{
		PCK->Client_CaveMiniGameEnded(this);
		PCK->ResolveCaveDig(this, Hits, Misses); // may pull an embedded find out of the wall: last
	}
	else
	{
		CancelMiningSession(PC);
	}
}

void ACaveWorkNode::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished || !DigState.bActive || !IsActiveMiner(PC))
	{
		return;
	}
	DigState.bActive = false;
	SyncDigState(true);
	SetActorTickEnabled(false);
	CancelMiningSession(PC);
	if (PC && Reason == ERYTactileEndReason::TooFar)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Damardan cok uzaklastin, kazi iptal edildi.")), ENotifySeverity::Warning);
	}
}

void ACaveWorkNode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && DigState.bActive)
	{
		if (!ActiveMiner.IsValid())
		{
			DigState.bActive = false;
			SyncDigState(true);
			CancelMiningSession(nullptr);
		}
		else if (GetCurrentWorldTime() - DigState.SessionStartServerTime > TactileMaxSessionSeconds)
		{
			APC_PrisonerController* Idle = Cast<APC_PrisonerController>(ActiveMiner.Get());
			EndTactileDig(Idle, false);
			if (Idle)
			{
				Idle->Client_ShowStatusMessage(FText::FromString(TEXT("Kazi cok uzun surdu, damari biraktin.")), ENotifySeverity::Warning);
			}
			return;
		}
		else if (VeinMode == ECaveVeinMode::WeakSpotCrack)
		{
			// The crack runs out on the server's clock, whatever the client says
			ApplyWeakSpotTimeouts(GetCurrentWorldTime());
			SyncDigState();
			if (WeakMisses >= WeakSpotMaxMisses)
			{
				EndTactileDig(Cast<APC_PrisonerController>(ActiveMiner.Get()), true);
				return;
			}
		}
	}
	if (DigState.bActive)
	{
		UpdateDigVisuals();
	}
	else
	{
		SetActorTickEnabled(false);
	}
}

void ACaveWorkNode::OnRep_DigState()
{
	if (DigState.bActive)
	{
		SetActorTickEnabled(true);
		UpdateDigVisuals();
	}
	else
	{
		HideDigVisuals();
		if (!HasAuthority())
		{
			SetActorTickEnabled(false);
		}
	}
}

UStaticMeshComponent* ACaveWorkNode::MakeDigMesh(const FName& Name, UStaticMesh* Mesh)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, Name);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(false);
	C->SetupAttachment(RootComponent);
	C->RegisterComponent();
	C->SetUsingAbsoluteLocation(true);
	C->SetUsingAbsoluteRotation(true);
	C->SetUsingAbsoluteScale(true);
	return C;
}

void ACaveWorkNode::HideDigVisuals()
{
	for (UStaticMeshComponent* C : CrackMarks)
	{
		if (C) C->SetVisibility(false);
	}
	for (UStaticMeshComponent* C : LockStones)
	{
		if (C) C->SetVisibility(false);
	}
}

void ACaveWorkNode::UpdateDigVisuals()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	const float Pulse = 0.5f + 0.5f * FMath::Sin(static_cast<float>(ServerNow) * 11.f);
	const FQuat FaceRot = FRotationMatrix::MakeFromXZ(DigState.FaceNormal, DigState.FaceUp).ToQuat();

	if (!DigState.bDiamond)
	{
		UStaticMesh* Mesh = CrackMarkMesh ? CrackMarkMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		while (CrackMarks.Num() < 3 && Mesh)
		{
			UStaticMeshComponent* C = MakeDigMesh(*FString::Printf(TEXT("DigCrack%d"), CrackMarks.Num()), Mesh);
			CrackMarks.Add(C);
			CrackMids.Add(URYTactileFX::Paint(C, CrackHot, 8.f));
		}
		const FBox2D R = GetWeakSpotRect(DigState.SessionId, DigState.SpotIndex, DigState.Hits);
		FVector N;
		const FVector At = StickToRock(AreaToFace(R.GetCenter()), &N);
		const float W = R.GetSize().X * DigState.Scale;
		const float H = R.GetSize().Y * DigState.Scale;
		const float Elapsed = static_cast<float>(ServerNow - DigState.SpotStartServerTime);
		const float Left = DigState.SpotTimeLimit > 0.f ? FMath::Clamp(1.f - Elapsed / DigState.SpotTimeLimit, 0.f, 1.f) : 1.f;
		const FLinearColor Col = FLinearColor::LerpUsingHSV(CrackCold, CrackHot, Left);
		const float Glow = (Elapsed < 0.f ? 10.f : 4.f + 9.f * Left) * (0.75f + 0.25f * Pulse);
		// a jagged crack: a long slash, a branch and a short spur, all on the rock face
		const struct { float Along, Up, Len, Thick, Roll; } Parts[3] = {
			{0.f, 0.f, 0.95f, 0.30f, 18.f}, {0.18f, 0.22f, 0.5f, 0.2f, -38.f}, {-0.25f, -0.18f, 0.36f, 0.18f, 62.f}};
		for (int32 i = 0; i < CrackMarks.Num(); ++i)
		{
			UStaticMeshComponent* C = CrackMarks[i];
			if (!C) continue;
			const FVector Loc = At + DigState.FaceRight * (Parts[i].Along * W) + DigState.FaceUp * (Parts[i].Up * H) + N * 0.6f;
			const FQuat Rot = FaceRot * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Parts[i].Roll));
			C->SetWorldLocationAndRotation(Loc, Rot);
			C->SetWorldScale3D(SizeToScale(C, FVector(1.2f, FMath::Max(4.f, W * Parts[i].Len), FMath::Max(1.2f, H * Parts[i].Thick))));
			C->SetVisibility(true);
			if (CrackMids.IsValidIndex(i) && CrackMids[i])
			{
				CrackMids[i]->SetVectorParameterValue(TEXT("Color"), Col);
				CrackMids[i]->SetScalarParameterValue(TEXT("Glow"), Glow);
			}
		}
		return;
	}

	// Diamond: four lock stones around the diamond; the next one glows, broken ones are gone
	UStaticMesh* Mesh = LockStoneMesh ? LockStoneMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	while (LockStones.Num() < LockStoneCount && Mesh)
	{
		UStaticMeshComponent* C = MakeDigMesh(*FString::Printf(TEXT("DigLockStone%d"), LockStones.Num()), Mesh);
		LockStones.Add(C);
		DigMids.Add(URYTactileFX::Paint(C, LockDull, LockDullGlow));
	}
	// a vein with no mesh of its own (placed bare): a glowing stand-in diamond in the middle
	if (LockStones.Num() == LockStoneCount && (!StationMesh || !StationMesh->GetStaticMesh()))
	{
		if (UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
		{
			UStaticMeshComponent* Core = MakeDigMesh(TEXT("DigDiamondCore"), Cube);
			LockStones.Add(Core);
			DigMids.Add(URYTactileFX::Paint(Core, FLinearColor(0.55f, 0.95f, 1.f), 6.f));
		}
	}
	if (LockStones.IsValidIndex(LockStoneCount) && LockStones[LockStoneCount])
	{
		const float D = FMath::Min(DiamondHitRadius, DigState.RingRadius * 0.55f) * 1.6f / 100.f;
		LockStones[LockStoneCount]->SetWorldLocationAndRotation(DigState.FaceCenter,
			FaceRot * FQuat::MakeFromEuler(FVector(45.f, 35.f, 0.f)));
		LockStones[LockStoneCount]->SetWorldScale3D(FVector(D));
		LockStones[LockStoneCount]->SetVisibility(true);
	}
	const int32 Next = GetNextLockStone();
	for (int32 i = 0; i < FMath::Min(LockStones.Num(), LockStoneCount); ++i)
	{
		UStaticMeshComponent* C = LockStones[i];
		if (!C) continue;
		bool bBroken = false;
		for (int32 k = 0; k < DigState.Hits && k < DigState.LockOrder.Num(); ++k)
		{
			bBroken |= DigState.LockOrder[k] == i;
		}
		C->SetVisibility(!bBroken);
		if (bBroken) continue;
		FVector N;
		const FVector At = StickToRock(GetDiamondPartWorld(i), &N);
		const float D = LockStoneHitRadius * 2.f / 100.f;
		C->SetWorldLocationAndRotation(At + N * 2.f, FaceRot * FQuat(FVector::ForwardVector, 0.6f * i));
		C->SetWorldScale3D(SizeToScale(C, FVector(D * 0.6f, D * 1.1f, D * 0.85f) * 100.f));
		UMaterialInstanceDynamic* M = DigMids.IsValidIndex(i) ? DigMids[i].Get() : nullptr;
		if (M)
		{
			const bool bNext = i == Next;
			M->SetVectorParameterValue(TEXT("Color"), bNext ? LockGlow : LockDull);
			M->SetScalarParameterValue(TEXT("Glow"), bNext ? 3.f + 5.f * Pulse : LockDullGlow);
		}
	}
}

void ACaveWorkNode::Multicast_StrikeFx_Implementation(FVector_NetQuantize Loc, FVector_NetQuantizeNormal Normal, uint8 Kind, uint8 Count, APawn* Striker)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	++LocalStrikeFx;
	TWeakObjectPtr<APawn> WeakStriker(Striker);
	const FVector L = Loc;
	const FVector N = Normal;
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this, L, N, Kind, Count, WeakStriker]()
	{
		PlayStrikeFxNow(L, N, Kind, Count, WeakStriker.Get());
	}), StrikeContactDelay, false);
}

void ACaveWorkNode::PlayStrikeFxNow(FVector Loc, FVector Normal, uint8 Kind, uint8 Count, APawn* Striker)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Striker);
	const bool bMine = Prisoner && Prisoner->IsLocallyControlled();
	switch (Kind)
	{
	case 0: // the crack: chips, sparks, a rising ring
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Chips(RockChipColor, 10), StrikeNiagara);
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Sparks(9));
		ARYRockChips::Spawn(this, Loc + Normal * 4.f, nullptr, 7); // real stone pieces fly off the crack
		++LocalRockChipBursts;
		URYTactileFX::Flash(this, Loc + Normal * 10.f, FLinearColor(1.f, 0.6f, 0.25f), 1800.f, 240.f, 0.12f);
		URYTactileFX::Sound(this, StrikeSound, ERYProcSfx::Crack, Loc, 1.f, 1.f + 0.12f * Count);
		if (bMine) URYTactileFX::HitStop(Prisoner, 0.07f, 0.65f);
		break;
	case 2: // the diamond cracked
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Sparks(16), DiamondCrackNiagara);
		URYTactileFX::Flash(this, Loc + Normal * 8.f, FLinearColor(0.7f, 0.95f, 1.f), 4200.f, 320.f, 0.28f, 0.6f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Loc, 1.2f, 1.7f);
		if (bMine) URYTactileFX::HitStop(Prisoner, 0.12f, 1.1f);
		break;
	case 3: // a lock stone came off
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Chips(RockChipColor, 14), StrikeNiagara);
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Dust(FLinearColor(0.4f, 0.36f, 0.3f), 6));
		ARYRockChips::Spawn(this, Loc + Normal * 4.f, nullptr, 9); // the lock stone breaks into pieces
		++LocalRockChipBursts;
		URYTactileFX::Flash(this, Loc + Normal * 8.f, LockGlow, 1400.f, 200.f, 0.12f);
		URYTactileFX::Sound(this, StrikeSound, ERYProcSfx::Crack, Loc, 1.f, 1.05f + 0.1f * Count);
		if (bMine) URYTactileFX::HitStop(Prisoner, 0.08f, 0.7f);
		break;
	default: // bare rock / the wrong stone: a dull blow and dust
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Dust(FLinearColor(0.36f, 0.32f, 0.27f), 6));
		URYTactileFX::Sound(this, StrikeSound, ERYProcSfx::Thud, Loc, 0.7f, Kind == 4 ? 0.7f : 0.82f);
		if (bMine) URYTactileFX::Kick(Prisoner, Kind == 4 ? 0.45f : 0.25f);
		break;
	}
}
