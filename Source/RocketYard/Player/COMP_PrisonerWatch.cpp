#include "Player/COMP_PrisonerWatch.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Core/GM_PrisonIsland.h"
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
	constexpr float WalkNoise = 0.5f, RunNoise = 1.f; // G-233: steps that a guard hears, on the scale of the ear: two waves and three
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
	DOREPLIFETIME_CONDITION(UCOMP_PrisonerWatch, bStepsHeard, COND_OwnerOnly);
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
	const FVector At = Prisoner->GetActorLocation();
	const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();

	ERYWatched Is = ERYWatched::Unseen;
	ERYSteps Steps = ERYSteps::None;
	if (Stash && !Stash->bIsInSolitaryCell && !AGM_PrisonIsland::IsInFreeYard(World, At))
	{
		for (TActorIterator<AAI_GuardPatrol> It(World); It && (Is != ERYWatched::Seen || Steps != ERYSteps::Run); ++It)
		{
			if (It->GetDownPhase() != 0)
			{
				continue;
			}
			Steps = FMath::Max(Steps, It->HearStepsOf(Prisoner));
			if (Is == ERYWatched::Seen || It->CanSeePrisoner(Prisoner))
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

	const URYGuardDirectorSubsystem* Director = World->GetSubsystem<URYGuardDirectorSubsystem>();
	const float Feet = Steps == ERYSteps::Run ? RunNoise : Steps == ERYSteps::Walk ? WalkNoise : 0.f;
	Noise = static_cast<uint8>(FMath::RoundToInt(255.f * FMath::Max(Feet, Director ? Director->GetNoiseAt(At) : 0.f)));
	bStepsHeard = Steps != ERYSteps::None;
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
