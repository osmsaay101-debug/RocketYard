#include "AI_And_Events/TowerWatch.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/Curfew.h"
#include "AI_And_Events/SmokeCloud.h"
#include "Components/CapsuleComponent.h"
#include "Components/SpotLightComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/DataTable.h"
#include "Engine/SpotLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerWatch.h"
#include "UObject/ConstructorHelpers.h"

namespace TowerWatchLocal
{
	constexpr float WatchEvery = 0.1f;
	constexpr float CallEvery = 1.5f;
	constexpr double MostAway = 4500.0;  // the light goes after nobody farther than this
	constexpr double BeamLength = 2615.0; // of SM_GuardTower_SearchlightBeam, and how wide its end is
	constexpr double BeamEnd = 438.0;

	void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Message)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(Message), ENotifySeverity::Danger);
		}
	}

	/** At night outside, and nobody has him or lets him go yet */
	bool IsWanted(const ACH_Prisoner* Prisoner)
	{
		const UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
		if (!Stash || Stash->bIsInSolitaryCell || !Prisoner->GetController() || Prisoner->IsTased() || Prisoner->IsAdminSpectating() || Prisoner->HasAdminCheat(EAdminCheat::Unseen))
		{
			return false;
		}
		const UWorld* World = Prisoner->GetWorld();
		const FVector At = Prisoner->GetActorLocation();
		const URYCurfewSubsystem* Curfew = URYCurfewSubsystem::Get(World);
		return Stash->PassGoodUntil <= World->GetTimeSeconds() && !(Curfew && Curfew->IsLate(Prisoner))
			&& !AGM_PrisonIsland::IsInsideCellblock(At) && !AGM_PrisonIsland::IsOnDormPier(At) && !AGM_PrisonIsland::IsInFreeYard(World, At);
	}
}

ATowerWatch::ATowerWatch()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	static ConstructorHelpers::FObjectFinder<UDataTable> Found(TEXT("/Game/Data/DT_TowerWatch.DT_TowerWatch"));
	Table = Found.Object;
}

void ATowerWatch::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ATowerWatch, Aims);
}

void ATowerWatch::Man(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client || TActorIterator<ATowerWatch>(World))
	{
		return;
	}
	for (TActorIterator<ASpotLight> It(World); It; ++It)
	{
		if (It->ActorHasTag(TEXT("WatchtowerSearchlight")))
		{
			World->SpawnActor<ATowerWatch>();
			return;
		}
	}
}

bool ATowerWatch::IsLit(const ACH_Prisoner* Prisoner)
{
	if (Prisoner)
	{
		for (TActorIterator<ATowerWatch> It(Prisoner->GetWorld()); It; ++It)
		{
			const double* At = It->LitAt.Find(Prisoner);
			return At && Prisoner->GetWorld()->GetTimeSeconds() - *At < 0.35;
		}
	}
	return false;
}

void ATowerWatch::FindLamps()
{
	if (Table && Table->GetRowStruct() == FTowerWatchRow::StaticStruct())
	{
		for (const TPair<FName, uint8*>& Pair : Table->GetRowMap())
		{
			Rows.Add(reinterpret_cast<const FTowerWatchRow*>(Pair.Value));
		}
	}
	Rows.RemoveAll([](const FTowerWatchRow* Row) { return Row->Stops.Num() == 0; });
	for (const FTowerWatchRow* Row : Rows)
	{
		ASpotLight* Best = nullptr;
		for (TActorIterator<ASpotLight> It(GetWorld()); It; ++It)
		{
			if (It->ActorHasTag(TEXT("WatchtowerSearchlight")) && FVector::Dist(It->GetActorLocation(), Row->Lamp) < 600.0)
			{
				Best = *It;
			}
		}
		Lamps.Add(Best);
		Shown.Add(Row->Stops[0]);
	}
	Towers.SetNum(Rows.Num());
	if (HasAuthority())
	{
		for (const FVector& At : Shown)
		{
			Aims.Add(At);
		}
	}
}

void ATowerWatch::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Lamps.Num() == 0)
	{
		FindLamps();
		if (Lamps.Num() == 0)
		{
			SetActorTickEnabled(false);
			return;
		}
	}
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	if (!GS || GS->CurrentPhase == EDayPhase::Day)
	{
		LitAt.Reset();
		return; // the lamps are off
	}
	if (HasAuthority())
	{
		WatchTimer += DeltaSeconds;
		const bool bWatch = WatchTimer >= TowerWatchLocal::WatchEvery;
		for (int32 i = 0; i < Rows.Num(); ++i)
		{
			if (bWatch && GS->CurrentPhase == EDayPhase::Night)
			{
				Watch(i, WatchTimer);
			}
			Sweep(i, DeltaSeconds);
			Aims[i] = Shown[i];
		}
		WatchTimer = bWatch ? 0.f : WatchTimer;
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	for (int32 i = 0; i < Lamps.Num(); ++i)
	{
		if (!HasAuthority() && Aims.IsValidIndex(i))
		{
			Shown[i] = FMath::VInterpTo(Shown[i], FVector(Aims[i]), DeltaSeconds, 6.f);
		}
		ASpotLight* Lamp = Lamps[i].Get();
		if (!Lamp)
		{
			continue;
		}
		const FVector To = Shown[i] - Lamp->GetActorLocation();
		const double Away = FMath::Max(300.0, To.Size());
		const float Cone = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan(Rows[i]->PoolRadius / Away)), 4.f, 40.f);
		Lamp->SetActorRotation(To.Rotation());
		if (USpotLightComponent* Light = Lamp->SpotLightComponent; Light && FMath::Abs(Light->OuterConeAngle - Cone) > 0.2f)
		{
			Light->SetOuterConeAngle(Cone);
			Light->SetInnerConeAngle(0.7f * Cone);
		}
		// The light in the air ends where it meets the ground
		TArray<AActor*> Parts;
		Lamp->GetAttachedActors(Parts);
		for (AActor* Part : Parts)
		{
			if (Part->ActorHasTag(TEXT("NightLampBeam")))
			{
				const double Wide = Rows[i]->PoolRadius / TowerWatchLocal::BeamEnd;
				Part->SetActorRelativeScale3D(FVector(Away / TowerWatchLocal::BeamLength, Wide, Wide));
			}
		}
	}
}

void ATowerWatch::Sweep(int32 Tower, float DeltaSeconds)
{
	const FTowerWatchRow& Row = *Rows[Tower];
	FTower& Mine = Towers[Tower];
	if (Mine.Held.IsValid())
	{
		Shown[Tower] = FMath::VInterpConstantTo(Shown[Tower], Mine.LastSeen, DeltaSeconds, Row.FollowSpeed);
		return;
	}
	if (Mine.Rest > 0.f)
	{
		Mine.Rest -= DeltaSeconds;
		return;
	}
	const FVector& Goal = Row.Stops[Mine.Stop];
	Shown[Tower] = FMath::VInterpConstantTo(Shown[Tower], Goal, DeltaSeconds, Row.SweepSpeed);
	if (Shown[Tower].Equals(Goal, 5.0))
	{
		Mine.Rest = Row.StopSeconds;
		Mine.Stop = (Mine.Stop + 1) % Row.Stops.Num();
	}
}

bool ATowerWatch::Falls(int32 Tower, const ACH_Prisoner* Prisoner) const
{
	const ASpotLight* Lamp = Lamps[Tower].Get();
	if (!Lamp)
	{
		return false;
	}
	const FVector Eye = Lamp->GetActorLocation(), At = Prisoner->GetActorLocation();
	if (FVector::Dist2D(At, Eye) > TowerWatchLocal::MostAway || FMath::PointDistToLine(At, (Shown[Tower] - Eye).GetSafeNormal(), Eye) > Rows[Tower]->PoolRadius
		|| UCOMP_PrisonerWatch::IsCoveredFrom(Prisoner, Eye) || ASmokeCloud::Hides(GetWorld(), Eye, At))
	{
		return false;
	}
	const float Half = Prisoner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TowerWatch), false, Prisoner);
	for (const double Up : { Half - 22.0, 0.24 * Half })
	{
		// From him to the lamp: what stands right at the lamp is its own tower
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, Up), Eye, ECC_Visibility, Params) || FVector::Dist(Hit.ImpactPoint, Eye) < 350.0)
		{
			return true;
		}
	}
	return false;
}

void ATowerWatch::Watch(int32 Tower, float DeltaSeconds)
{
	const FTowerWatchRow& Row = *Rows[Tower];
	FTower& Mine = Towers[Tower];
	const double Now = GetWorld()->GetTimeSeconds();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!TowerWatchLocal::IsWanted(Prisoner) || !Falls(Tower, Prisoner))
		{
			if (float* Seen = Mine.Seen.Find(Prisoner))
			{
				*Seen = FMath::Max(0.f, *Seen - DeltaSeconds);
			}
			continue;
		}
		LitAt.Add(Prisoner, Now);
		float& Seen = Mine.Seen.FindOrAdd(Prisoner);
		Seen = FMath::Min(Row.NoticeSeconds, Seen + DeltaSeconds);
		if (Seen >= Row.NoticeSeconds && !Mine.Held.IsValid())
		{
			Mine.Held = Prisoner;
			Mine.Lost = Mine.Call = 0.f;
			Mine.Comes = AAI_GuardPatrol::CallToLight(Prisoner, Row.CallReach, nullptr);
			Mine.Call = TowerWatchLocal::CallEvery;
			TowerWatchLocal::Tell(Prisoner, Mine.Comes.IsValid() ? TEXT("Kule ışığı üstünde! Gardiyan seni fark etti, geliyor!") : TEXT("Kule ışığı üstünde! Işıktan çık!"));
			UE_LOG(LogTemp, Log, TEXT("[G-366] tower %d has %s, comes: %s"), Tower, *Prisoner->GetName(), *GetNameSafe(Mine.Comes.Get()));
		}
	}

	ACH_Prisoner* Held = Mine.Held.Get();
	if (!Held)
	{
		return;
	}
	const double* Lit = LitAt.Find(Held);
	const bool bLit = Lit && *Lit == Now && Falls(Tower, Held);
	if (bLit)
	{
		Mine.Lost = 0.f;
		Mine.LastSeen = Held->GetActorLocation();
		Mine.Call -= DeltaSeconds;
		if (Mine.Call <= 0.f)
		{
			Mine.Call = TowerWatchLocal::CallEvery;
			Mine.Comes = AAI_GuardPatrol::CallToLight(Held, Row.CallReach, Mine.Comes.Get());
		}
		return;
	}
	Mine.Lost += DeltaSeconds;
	if (Mine.Lost >= Row.LoseSeconds || !TowerWatchLocal::IsWanted(Held))
	{
		Mine.Held.Reset();
		Mine.Seen.Reset();
		Mine.Comes.Reset();
		for (int32 i = 0; i < Row.Stops.Num(); ++i) // it goes on from the nearest place
		{
			if (FVector::DistSquared2D(Row.Stops[i], Shown[Tower]) < FVector::DistSquared2D(Row.Stops[Mine.Stop], Shown[Tower]))
			{
				Mine.Stop = i;
			}
		}
	}
}
