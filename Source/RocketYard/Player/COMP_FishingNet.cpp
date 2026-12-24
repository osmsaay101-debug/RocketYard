#include "Player/COMP_FishingNet.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/FishingNet.h"
#include "WorkStations/RYWorkCoopSubsystem.h"

UCOMP_FishingNet::UCOMP_FishingNet()
{
	WarmUp = 0.1f;
	RunDown = 0.2f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/Tools/Net/SM_Tool_Net.SM_Tool_Net"));
	BodyMesh = BodyFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RopeFinder(TEXT("/Game/Art/Tools/Net/SM_Tool_NetRope.SM_Tool_NetRope"));
	RopeInHand = RopeFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> Whoosh1(TEXT("/Game/Audio/Player/SW_Sickle_Swing_1.SW_Sickle_Swing_1"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Whoosh2(TEXT("/Game/Audio/Player/SW_Sickle_Swing_2.SW_Sickle_Swing_2"));
	ThrowSounds = { Whoosh1.Object, Whoosh2.Object };
}

void UCOMP_FishingNet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_FishingNet, Net);
}

bool UCOMP_FishingNet::IsOwned() const
{
	const UCOMP_PrisonerStash* Stash = Prisoner()->GetStashComponent();
	return Stash && Stash->HasFishingNet();
}

UStaticMesh* UCOMP_FishingNet::GetBodyMesh() const
{
	return IsValid(Net) ? RopeInHand : BodyMesh;
}

float UCOMP_FishingNet::GetRestLeft() const
{
	return GetWorld() ? FMath::Max(0.f, static_cast<float>(FoldedAt - GetWorld()->GetTimeSeconds())) : 0.f;
}

FVector UCOMP_FishingNet::GetRopeHand() const
{
	const UStaticMeshComponent* Tool = Prisoner()->EquippedToolMesh;
	return Tool ? Tool->GetComponentTransform().TransformPosition(RopeEnd) : Prisoner()->GetActorLocation();
}

void UCOMP_FishingNet::SetHeld(bool bHeld)
{
	if (bHeld && !IsValid(Net) && GetRestLeft() > 0.f)
	{
		return; // still folding it
	}
	if (!bHeld && Charge > 0.f && MayRun())
	{
		Prisoner()->GetToolsComponent()->PlayTactileSwing(); // the own view does not wait for the server
	}
	Super::SetHeld(bHeld);
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void UCOMP_FishingNet::ServerSwitched(bool bRun, double Now)
{
	// Who and how often: UCOMP_PowerTool::Server_SetRunning. How far it flies follows from the server's own clock.
	if (IsValid(Net))
	{
		ChargeStart = -1.0;
		return; // it asks whether the button is held (AFishingNet::IsPulled)
	}
	if (bRun)
	{
		ChargeStart = Now >= FoldedAt - 0.15 ? Now : -1.0; // his own machine counted it too, a little later
		return;
	}
	const double Since = ChargeStart;
	ChargeStart = -1.0;
	if (Since >= 0.0 && MayRun())
	{
		ServerThrow(FMath::Clamp(static_cast<float>(Now - Since) / FMath::Max(0.1f, AFishingNet::Settings().ChargeSeconds), 0.f, 1.f));
	}
}

void UCOMP_FishingNet::ServerThrow(float Power)
{
	ACH_Prisoner* Me = Prisoner();
	if (!AGM_PrisonIsland::IsNearFishingPier(GetWorld(), Me->GetActorLocation()))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Me->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balikcilik sadece balikcilik iskelesi cevresinde yapilabilir!")), ENotifySeverity::Warning);
		}
		return;
	}
	const FFishingNetRow& Set = AFishingNet::Settings();
	const FRotator Aim = Me->GetControlRotation();
	const FVector Ahead = FRotator(0.f, Aim.Yaw, 0.f).Vector();
	const FVector From = Me->GetActorLocation() + Ahead * 60.0 + FVector(0.0, 0.0, 45.0);
	// Straight up or at his feet he cannot throw it
	const FVector Way = FRotator(FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch), -25.f, 40.f), Aim.Yaw, 0.f).Vector();

	FActorSpawnParameters Params;
	Params.Owner = Me;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Net = GetWorld()->SpawnActor<AFishingNet>(AFishingNet::StaticClass(), From, FRotator(0.f, Aim.Yaw, 0.f), Params);
	if (!Net)
	{
		return;
	}
	Net->Throw(Me, Way * FMath::Lerp(Set.ThrowMin, Set.ThrowMax, Power) + FVector(0.0, 0.0, 260.0));
	Me->GetToolsComponent()->Multicast_PlayToolSwing(false);
	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Me->GetController(), EWorkJobType::Fishing, Me->GetActorLocation());
	}
	NetChanged();
}

void UCOMP_FishingNet::ServerNetBack(AFishingNet* Which)
{
	if (GetOwner()->HasAuthority() && Net == Which)
	{
		Net = nullptr;
		ChargeStart = -1.0;
		NetChanged();
	}
}

void UCOMP_FishingNet::OnTakenOut(bool bInHand)
{
	Charge = 0.f;
	if (!bInHand && GetOwner()->HasAuthority() && IsValid(Net))
	{
		Net->Destroy(); // he let go of the rope; EndPlay tells ServerNetBack
	}
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void UCOMP_FishingNet::OnRep_Net()
{
	NetChanged();
}

void UCOMP_FishingNet::NetChanged()
{
	if (!GetWorld() || !Prisoner() || Prisoner()->IsActorBeingDestroyed())
	{
		return;
	}
	Charge = 0.f;
	if (IsValid(Net))
	{
		if (GetWorld()->IsGameWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer && ThrowSounds.Num() > 0)
		{
			UGameplayStatics::SpawnSoundAttached(ThrowSounds[FMath::RandRange(0, ThrowSounds.Num() - 1)], Prisoner()->EquippedToolMesh, NAME_None, FVector::ZeroVector,
				EAttachLocation::KeepRelativeOffset, true, 0.6f, FMath::FRandRange(0.72f, 0.8f), 0.f, Hearing);
		}
	}
	else
	{
		FoldedAt = GetWorld()->GetTimeSeconds() + AFishingNet::Settings().RestSeconds;
		Raised = 0.f; // the folded net comes up from below
	}
	Prisoner()->GetToolsComponent()->RefreshEquippedToolVisuals();
}

void UCOMP_FishingNet::UpdateFeel(float DeltaSeconds)
{
	Super::UpdateFeel(DeltaSeconds);
	const bool bOut = IsValid(Net);
	const bool bPulls = bOut && IsOn() && (Net->GetPhase() == EFishingNetPhase::Soaking || Net->GetPhase() == EFishingNetPhase::Hauled);
	Charge = !bOut && IsOn() && GetRestLeft() <= 0.f ? FMath::Min(1.f, Charge + DeltaSeconds / FMath::Max(0.1f, AFishingNet::Settings().ChargeSeconds)) : 0.f;
	PullShare = FMath::FInterpConstantTo(PullShare, bPulls ? 1.f : 0.f, DeltaSeconds, 5.f);
	if (bPulls)
	{
		// The fuller, the slower his arms
		Stroke += DeltaSeconds * FMath::Max(3.2f, 6.f - 0.35f * Net->GetNumCaught());
	}
}

FTransform UCOMP_FishingNet::GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const
{
	const float Back = FMath::InterpEaseOut(0.f, 1.f, Charge, 2.f);
	const float Sway = FMath::Sin(Clock * 2.1f);
	FVector Move(-9.0 * Back, 7.0 * Back, 5.0 * Back + 0.35 * Sway);
	FRotator Turn(-26.f * Back + 1.2f * Sway, 22.f * Back, 18.f * Back);
	if (PullShare > 0.f)
	{
		// Hand over hand: a long pull to the hip, a quick reach forward
		const float At = FMath::Frac(Stroke / UE_TWO_PI);
		const float Reach = At < 0.68f ? 1.f - FMath::SmoothStep(0.f, 0.68f, At) : FMath::SmoothStep(0.68f, 1.f, At);
		Move += FVector(-7.0 + 12.0 * Reach, 1.5 - 2.5 * Reach, -3.0 + 5.0 * Reach) * PullShare;
		Turn += FRotator(-8.f + 14.f * Reach, 0.f, 5.f - 8.f * Reach) * PullShare;
	}
	return Super::GetViewPose(Loc + Move, Rot + Turn, Scale);
}

void UCOMP_FishingNet::Debug_Own()
{
	Prisoner()->GetStashComponent()->bHasFishingNet = true;
}

FString UCOMP_FishingNet::Debug_Say() const
{
	return FString::Printf(TEXT("charge %.2f out %d"), Charge, IsValid(Net));
}
