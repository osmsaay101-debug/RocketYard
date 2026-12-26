#include "Player/COMP_PrisonerWatch.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/FarmCropPlot.h"

namespace
{
	constexpr float NearDistance = 1400.f; // a guard he cannot forget about
}

UCOMP_PrisonerWatch::UCOMP_PrisonerWatch()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = 0.25f;
}

void UCOMP_PrisonerWatch::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerWatch, Watched, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerWatch, Noise, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerWatch, HonestCount, COND_OwnerOnly);
}

void UCOMP_PrisonerWatch::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwner());
	UWorld* World = GetWorld();
	if (!Prisoner || !World || !Prisoner->HasAuthority())
	{
		return;
	}
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const double Now = World->GetTimeSeconds();
	const FVector At = Prisoner->GetActorLocation();
	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	const bool bNight = GS && GS->CurrentPhase == EDayPhase::Night;

	ERYWatched Is = ERYWatched::Unseen;
	if (Stash && !Stash->bIsInSolitaryCell && !AGM_PrisonIsland::IsInFreeYard(World, At))
	{
		for (TActorIterator<AAI_GuardPatrol> It(World); It && Is != ERYWatched::Seen; ++It)
		{
			if (It->GetDownPhase() != 0)
			{
				continue;
			}
			if (It->CanSeePrisoner(Prisoner))
			{
				Is = ERYWatched::Seen;
			}
			else if (FVector::DistSquared(It->GetActorLocation(), At) < FMath::Square(FMath::Min(NearDistance, It->GetHearing())) && FMath::Abs(It->GetActorLocation().Z - At.Z) < 500.0) // G-171: this is the moment
			{
				Is = ERYWatched::Near;
			}
		}
	}
	if (Is != ERYWatched::Seen && Prisoner->bIsCrouched && IsInCover(Prisoner))
	{
		Is = ERYWatched::Hidden;
	}
	Watched = Is;
	if (Is == ERYWatched::Seen)
	{
		LastSeen = Now;
	}

	const URYGuardDirectorSubsystem* Director = World->GetSubsystem<URYGuardDirectorSubsystem>();
	Noise = static_cast<uint8>(FMath::RoundToInt(255.f * (Director ? Director->GetNoiseAt(At) : 0.f)));

	HonestLeft = FMath::Min(Rules.HonestPerMinute, HonestLeft + Rules.HonestPerMinute * DeltaTime / 60.f);
	// Forgotten slowly while no guard has him in view; at 100 the one at his side goes on looking (G-143)
	if (Stash && !bNight && Now - LastSeen > Rules.QuietAfter && Stash->SuspicionLevel > Rules.QuietFloor && Stash->SuspicionLevel < 100.f)
	{
		Stash->ReduceSuspicion(FMath::Min(Rules.QuietRelief * DeltaTime, Stash->SuspicionLevel - Rules.QuietFloor));
	}
}

bool UCOMP_PrisonerWatch::MakeNoise(const UObject* WorldContext, ACH_Prisoner* Who, const FVector& Where, ERYNoise Kind, float Scale)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	URYGuardDirectorSubsystem* Director = World && World->GetNetMode() != NM_Client ? World->GetSubsystem<URYGuardDirectorSubsystem>() : nullptr;
	if (Director && Kind == ERYNoise::Throw)
	{
		AAI_GuardPatrol::CallToTrick(World, EGuardTrick::Throw, Who, Where); // G-171
	}
	return Director && Director->AddNoise(Who, Where, FWatchRulesRow::Get().LoudnessOf(Kind) * Scale);
}

void UCOMP_PrisonerWatch::HonestWork(ACH_Prisoner* Who, float Scale)
{
	UCOMP_PrisonerWatch* Watch = Who && Who->HasAuthority() ? Who->GetWatchComponent() : nullptr;
	UCOMP_PrisonerStash* Stash = Who ? Who->GetStashComponent() : nullptr;
	const AGS_IslandState* GS = Watch ? Who->GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (!Watch || !Stash || Stash->SuspicionLevel <= 0.f || (GS && GS->CurrentPhase == EDayPhase::Night)
		|| Who->GetWorld()->GetTimeSeconds() - Watch->LastSeen > 1.5)
	{
		return; // nobody saw it
	}
	const float Relief = FMath::Min(FWatchRulesRow::Get().HonestRelief * Scale, Watch->HonestLeft);
	if (Relief > 0.1f)
	{
		Watch->HonestLeft -= Relief;
		++Watch->HonestCount;
		Stash->ReduceSuspicion(Relief);
	}
}

bool UCOMP_PrisonerWatch::IsInCover(const ACH_Prisoner* Who)
{
	const ADenseCornfieldManager* Field = Who ? ADenseCornfieldManager::Find(Who->GetWorld()) : nullptr;
	const FVector At = Who ? Who->GetActorLocation() : FVector::ZeroVector;
	return Field && FMath::Abs(At.Z - Field->GetActorLocation().Z) < 400.0 && Field->IsInsideField(At.X, At.Y)
		&& Who->GetVelocity().SizeSquared2D() < FMath::Square(FWatchRulesRow::Get().HideSpeed);
}

bool UCOMP_PrisonerWatch::IsCoveredFrom(const ACH_Prisoner* Who, const FVector& Eye)
{
	if (!Who)
	{
		return false;
	}
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const float SeenFrom = Who->bIsCrouched ? Rules.HideCrouch : Rules.HideWalk;
	return FVector::DistSquared2D(Who->GetActorLocation(), Eye) > FMath::Square(SeenFrom) && IsInCover(Who);
}
