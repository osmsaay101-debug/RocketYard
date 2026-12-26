#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/GuardWays.h"
#include "AI_And_Events/WatchRules.h"
#include "AI_And_Events/XRayFuseBox.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"

namespace
{
	constexpr float DirectorTickInterval = 2.0f;

	const FVector NightRetreatSpots[] = {
		FVector(3730.f, -14345.f, 490.f),   // Bridge checkpoint
		FVector(-2600.f, -5200.f, 450.f),   // Main road crossroads
	};
}

void URYGuardDirectorSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (InWorld.GetNetMode() == NM_Client)
	{
		return;
	}
	InWorld.GetTimerManager().SetTimer(
		DirectorTimerHandle,
		this,
		&URYGuardDirectorSubsystem::TickDirector,
		DirectorTickInterval,
		true,
		DirectorTickInterval);
}

void URYGuardDirectorSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DirectorTimerHandle);
	}
	Super::Deinitialize();
}

URYGuardDirectorSubsystem* URYGuardDirectorSubsystem::Get(const UObject* WorldContextObject)
{
	if (const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr)
	{
		return World->GetSubsystem<URYGuardDirectorSubsystem>();
	}
	return nullptr;
}

EContrabandPocketResult URYGuardDirectorSubsystem::EvaluateContrabandPocket(UWorld* World, ACH_Prisoner* Prisoner, const FInventoryItemData& /*FoundItem*/)
{
	if (!World || World->GetNetMode() == NM_Client || !Prisoner)
	{
		return EContrabandPocketResult::Clean;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController());
	URYGuardDirectorSubsystem* Director = World->GetSubsystem<URYGuardDirectorSubsystem>();

	AAI_GuardPatrol* WitnessGuard = nullptr;
	AAI_GuardPatrol* NearbyGuard = nullptr;
	float BestNearbyDistSq = FMath::Square(ContrabandHearRadius);
	float BestWitnessDistSq = MAX_flt;
	const bool bFreeYard = AGM_PrisonIsland::IsInFreeYard(World, Prisoner->GetActorLocation()); // G-127: nobody cares tonight

	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		AAI_GuardPatrol* Guard = *It;
		if (bFreeYard || !IsValid(Guard) || Guard->GetDownPhase() != 0)
		{
			continue;
		}
		const float DistSq = FVector::DistSquared(Guard->GetActorLocation(), Prisoner->GetActorLocation());
		if (DistSq > FMath::Square(ContrabandHearRadius))
		{
			continue;
		}
		if (Guard->CanSeePrisoner(Prisoner))
		{
			if (DistSq < BestWitnessDistSq)
			{
				BestWitnessDistSq = DistSq;
				WitnessGuard = Guard;
			}
		}
		else if (DistSq < BestNearbyDistSq && DistSq < FMath::Square(Guard->GetHearing())) // G-171: not when he is busy or on his break
		{
			BestNearbyDistSq = DistSq;
			NearbyGuard = Guard;
		}
	}

	EContrabandPocketResult Result = EContrabandPocketResult::Clean;
	if (WitnessGuard)
	{
		Result = EContrabandPocketResult::CaughtRedHanded;
		if (Stash)
		{
			Stash->AddSuspicion(ContrabandSuspicionCaught);
		}
		WitnessGuard->ProvokeByPrisoner(Prisoner);
		if (PC)
		{
			PC->Client_ShowStatusMessage(
				FText::FromString(TEXT("SUÇÜSTÜ! Gardiyan malı cebine atarken seni gördü!")),
				ENotifySeverity::Danger);
		}
	}
	else if (NearbyGuard)
	{
		Result = EContrabandPocketResult::Suspicious;
		if (Stash)
		{
			Stash->AddSuspicion(ContrabandSuspicionMild);
		}
		NearbyGuard->InvestigateSuspiciousPrisoner(Prisoner);
		if (PC)
		{
			PC->Client_ShowStatusMessage(
				FText::FromString(TEXT("Yakınında gardiyan var! Bir hışırtı duydu, üstünü aramaya geliyor!")),
				ENotifySeverity::Warning);
		}
	}
	else if (PC)
	{
		PC->Client_ShowStatusMessage(
			FText::FromString(TEXT("Kaçak eşya sessizce bel çantana girdi.")),
			ENotifySeverity::Success);
	}

	if (Director)
	{
		Director->LastPocketResult = Result;
	}
	return Result;
}

float URYGuardDirectorSubsystem::LevelNow(const FNoisePlace& Place) const
{
	return FMath::Max(0.f, Place.Level - FWatchRulesRow::Get().NoiseFade * static_cast<float>(GetWorld()->GetTimeSeconds() - Place.Since));
}

URYGuardDirectorSubsystem::FNoisePlace* URYGuardDirectorSubsystem::PlaceOf(const FVector& Where)
{
	const double Reach = FMath::Square(static_cast<double>(FWatchRulesRow::Get().NoisePlace));
	return NoisePlaces.FindByPredicate([&Where, Reach](const FNoisePlace& Place) { return FVector::DistSquared(Place.Where, Where) < Reach; });
}

bool URYGuardDirectorSubsystem::AddNoise(ACH_Prisoner* Who, const FVector& Where, float Loudness)
{
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client || Loudness <= 0.f)
	{
		return false;
	}
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const double Now = World->GetTimeSeconds();
	NoisePlaces.RemoveAll([this, Now](const FNoisePlace& Place) { return Now > Place.RestUntil && LevelNow(Place) <= 0.f; });
	FNoisePlace* Place = PlaceOf(Where);
	if (!Place)
	{
		Place = &NoisePlaces.AddDefaulted_GetRef();
		Place->Where = Where;
	}
	if (Now < Place->RestUntil)
	{
		return false;
	}
	Place->Level = FMath::Min(Rules.NoiseSpill, LevelNow(*Place) + Loudness);
	Place->Since = Now;
	if (Place->Level < Rules.NoiseSpill || AAI_GuardPatrol::IsWindowOpen(World, Where) || AAI_GuardPatrol::CallToNoise(World, Where, Rules.NoiseReach, 1) == 0)
	{
		return false; // not loud enough, on his break (G-171), or nobody is near enough to come: the next noise tries again
	}
	Place->Level = 0.f;
	Place->RestUntil = Now + Rules.NoiseRest;
	UE_LOG(LogTemp, Log, TEXT("Noise: a guard comes to %s (%s)"), *Where.ToCompactString(), Who ? *Who->GetName() : TEXT("nobody"));
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->GetController());
		if (PC && FVector::DistSquared(It->GetActorLocation(), Where) < FMath::Square(Rules.NoisePlace))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyan gürültüyü duydu, bakmaya geliyor!")), ENotifySeverity::Warning);
		}
	}
	return true;
}

float URYGuardDirectorSubsystem::GetNoiseAt(const FVector& Where) const
{
	const FNoisePlace* Place = const_cast<URYGuardDirectorSubsystem*>(this)->PlaceOf(Where);
	return Place ? FMath::Clamp(LevelNow(*Place) / FMath::Max(1.f, FWatchRulesRow::Get().NoiseSpill), 0.f, 1.f) : 0.f;
}

void URYGuardDirectorSubsystem::HushNoise(const FVector& Where)
{
	FNoisePlace* Place = GetWorld() ? PlaceOf(Where) : nullptr;
	if (Place)
	{
		Place->Level = 0.f;
		Place->RestUntil = GetWorld()->GetTimeSeconds() + FWatchRulesRow::Get().NoiseRest;
	}
}

void URYGuardDirectorSubsystem::NotifyFuseBoxSabotaged(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	if (URYGuardDirectorSubsystem* Director = World->GetSubsystem<URYGuardDirectorSubsystem>())
	{
		++Director->FuseSabotageCount;
	}
}

void URYGuardDirectorSubsystem::TickDirector()
{
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	const EDayPhase Phase = GS ? GS->CurrentPhase : EDayPhase::Day;

	if (Phase == EDayPhase::Day)
	{
		MenaceGauge = FMath::Max(0.f, MenaceGauge - 10.f * DirectorTickInterval);
		MenaceHighDuration = 0.f;
		TickFollowers();
		TickDayWatch(DirectorTickInterval);
	}
	else if (Phase == EDayPhase::Night)
	{
		TickNightMenace(DirectorTickInterval);
		TickFuseHabit(DirectorTickInterval);
	}
	else if (Phase == EDayPhase::EveningBridgeCheck)
	{
		TickFollowers();
		TickFuseHabit(DirectorTickInterval);
	}
}

void URYGuardDirectorSubsystem::TickFollowers()
{
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCOMP_PrisonerStash* Stash = It->GetStashComponent();
		if (Stash && !Stash->bIsInSolitaryCell && Stash->SuspicionLevel >= Rules.FollowFrom - 0.5f)
		{
			Followed.FindOrAdd(*It);
		}
	}
	for (auto It = Followed.CreateIterator(); It; ++It)
	{
		ACH_Prisoner* Prisoner = It.Key().Get();
		const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		if (!Stash || Stash->bIsInSolitaryCell || Stash->SuspicionLevel <= Rules.FollowUntil)
		{
			It.RemoveCurrent();
			continue;
		}
		if (AAI_GuardPatrol::CallToFollow(GetWorld(), Prisoner) && !It.Value())
		{
			It.Value() = true;
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Şüphen tavan yaptı, gardiyan peşine takıldı! Üstünü aramadan kaçağı teslim et ya da rüşvet ver.")), ENotifySeverity::Danger);
			}
		}
	}
}

void URYGuardDirectorSubsystem::TickDayWatch(float DeltaSeconds)
{
	NextDayWatchTimer -= DeltaSeconds; // the first visit does not come at once
	UWorld* World = GetWorld();
	if (!World || NextDayWatchTimer > 0.f)
	{
		return;
	}
	// G-171: who is where, and which places have had their visit
	const TConstArrayView<RYGuardWays::FArea> Areas = RYGuardWays::Areas();
	const double Now = World->GetTimeSeconds();
	while (LastVisits.Num() < Areas.Num())
	{
		LastVisits.Add(-1000.0);
	}
	TArray<float> Worst, Since;
	TArray<bool> Closed;
	Worst.Init(-1.f, Areas.Num());
	for (int32 i = 0; i < Areas.Num(); ++i)
	{
		Since.Add(static_cast<float>(Now - LastVisits[i]));
		Closed.Add(AAI_GuardPatrol::IsWindowOpen(World, Areas[i].Middle));
	}
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		const UCOMP_PrisonerStash* Stash = It->GetStashComponent();
		const int32 i = It->IsAdminSpectating() || !Stash || Stash->bIsInSolitaryCell ? INDEX_NONE : RYGuardWays::AreaAt(It->GetActorLocation());
		if (i != INDEX_NONE)
		{
			Worst[i] = FMath::Max(Worst[i], Stash->SuspicionLevel);
		}
	}
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		AAI_GuardPatrol* Guard = *It;
		if (!IsValid(Guard) || Guard->GetPost() != EGuardPost::Road || !Guard->CanAcceptDirectorWatch() || Guard->GetTurn().Step != FGuardTurn::EStep::Duty)
		{
			continue;
		}
		const int32 Next = RYGuardTurn::PickArea(Worst, Since, Closed);
		if (Next == INDEX_NONE)
		{
			break;
		}
		const FVector2D& Wait = FGuardRulesRow::Get().DutySeconds;
		if (Guard->GetTurn().Spent < FMath::Lerp(Wait.X, Wait.Y, FMath::Clamp(Worst[Next] / 100.0, 0.0, 1.0)))
		{
			continue;
		}
		Guard->StartVisit(Areas[Next].Middle, Areas[Next].Radius);
		LastVisits[Next] = Now;
		Closed[Next] = true;
		++DayWatchDispatchCount;
		UE_LOG(LogTemp, Log, TEXT("[G-171] %s goes to the %s (suspicion %.0f)"), *Guard->GetName(), *Areas[Next].Name.ToString(), Worst[Next]);
	}
}

void URYGuardDirectorSubsystem::TickNightMenace(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	AAI_GuardPatrol* ClosestGuard = nullptr;
	FVector Harried = FVector::ZeroVector;
	float BestDistSq = FMath::Square(MenaceRadius);

	for (TActorIterator<ACH_Prisoner> PIt(World); PIt; ++PIt)
	{
		ACH_Prisoner* Prisoner = *PIt;
		if (!IsValid(Prisoner) || Prisoner->IsAdminSpectating())
		{
			continue;
		}
		const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		if (Stash && Stash->bIsInSolitaryCell)
		{
			continue;
		}
		const FVector Loc = Prisoner->GetActorLocation();
		if (AGM_PrisonIsland::IsInsideCellblock(Loc) || AGM_PrisonIsland::IsOnDormPier(Loc) || AGM_PrisonIsland::IsInFreeYard(World, Loc))
		{
			continue;
		}

		for (TActorIterator<AAI_GuardPatrol> GIt(World); GIt; ++GIt)
		{
			AAI_GuardPatrol* Guard = *GIt;
			if (!IsValid(Guard) || Guard->GetPost() == EGuardPost::Mine)
			{
				continue;
			}
			const float DSq = FVector::DistSquared(Guard->GetActorLocation(), Loc);
			if (DSq < BestDistSq)
			{
				BestDistSq = DSq;
				ClosestGuard = Guard;
				Harried = Loc;
			}
		}
	}

	if (ClosestGuard)
	{
		MenaceGauge = FMath::Min(100.f, MenaceGauge + 6.f * DeltaSeconds);
	}
	else
	{
		MenaceGauge = FMath::Max(0.f, MenaceGauge - 8.f * DeltaSeconds);
		MenaceHighDuration = 0.f;
		return;
	}

	if (MenaceGauge >= MenaceHighThreshold)
	{
		MenaceHighDuration += DeltaSeconds;
		if (MenaceHighDuration >= MenaceHighHoldSeconds && !ClosestGuard->bIsAlerted)
		{
			FVector Retreat = NightRetreatSpots[MenaceRetreatCount % UE_ARRAY_COUNT(NightRetreatSpots)];
			if (ClosestGuard->GetPost() == EGuardPost::Dorm && AGM_PrisonIsland::IsOnDormIsland(ClosestGuard->GetActorLocation()))
			{
				// G-127: he keeps the watch in the yard and only goes to its other end
				for (const FVector& P : ClosestGuard->PatrolWaypoints)
				{
					Retreat = !AGM_PrisonIsland::IsOnDormIsland(Retreat) || FVector::DistSquared2D(P, Harried) > FVector::DistSquared2D(Retreat, Harried) ? P : Retreat;
				}
			}
			ClosestGuard->DirectToLocation(Retreat, 25.f, Retreat + FVector(500.f, 0.f, 0.f), EGuardAct::Watch);
			MenaceGauge = 20.f;
			MenaceHighDuration = 0.f;
			++MenaceRetreatCount;
		}
	}
	else
	{
		MenaceHighDuration = FMath::Max(0.f, MenaceHighDuration - DeltaSeconds);
	}
}

void URYGuardDirectorSubsystem::TickFuseHabit(float DeltaSeconds)
{
	if (FuseSabotageCount < 2)
	{
		return;
	}
	NextFuseInspectTimer -= DeltaSeconds;
	if (NextFuseInspectTimer > 0.f)
	{
		return;
	}
	NextFuseInspectTimer = 45.f;

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	AXRayFuseBox* FuseBox = nullptr;
	for (TActorIterator<AXRayFuseBox> It(World); It; ++It)
	{
		FuseBox = *It;
		break;
	}
	if (!FuseBox)
	{
		return;
	}

	AAI_GuardPatrol* NearestIdle = nullptr;
	float BestDistSq = FMath::Square(4500.f);
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		AAI_GuardPatrol* G = *It;
		if (IsValid(G) && G->CanAcceptDirectorWatch())
		{
			const float DSq = FVector::DistSquared(G->GetActorLocation(), FuseBox->GetActorLocation());
			if (DSq < BestDistSq)
			{
				BestDistSq = DSq;
				NearestIdle = G;
			}
		}
	}
	if (NearestIdle)
	{
		NearestIdle->DirectToLocation(FuseBox->GetActorLocation() + FuseBox->GetActorForwardVector() * 110.f, 10.f, FuseBox->GetActorLocation(), EGuardAct::Inspect);
	}
}
