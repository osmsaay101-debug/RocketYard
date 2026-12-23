#include "Player/COMP_PowerTool.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"

namespace
{
	constexpr float ToolSight = 400.f;          // as far as the pick looks
	constexpr float ToolFarAway = 3500.f;       // other prisoners' machines are only heard from here on
	constexpr float MachineBrightness = 4.f;    // no unit, like the headlamp (24): see LightMachine
}

UCOMP_PowerTool::UCOMP_PowerTool()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only with the machine in the hands
	PrimaryComponentTick.TickGroup = TG_PostPhysics;
	SetIsReplicatedByDefault(true);

	static ConstructorHelpers::FObjectFinder<USoundAttenuation> HearFinder(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	Hearing = HearFinder.Object;
}

void UCOMP_PowerTool::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PowerTool, bRunning);
}

ACH_Prisoner* UCOMP_PowerTool::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

bool UCOMP_PowerTool::IsOn() const
{
	return Prisoner()->IsLocallyControlled() ? bHeldDown : bRunning;
}

bool UCOMP_PowerTool::MayRun() const
{
	const ACH_Prisoner* Me = Prisoner();
	const URYTactileComponent* Tactile = Me->GetTactileComponent();
	return Me->GetEquippedToolSlot() == GetSlot() && IsOwned()
		&& !Me->IsTased() && !Me->IsGettingUp() && !Me->IsHandsUp() && Me->GetSeatPose() == ERYSeatPose::None
		&& !Me->GetHeldFloppingFish() && (!Me->GetCarriedActor() || MayCarry(*Me->GetCarriedActor())) && !(Tactile && Tactile->GetActiveStation());
}

void UCOMP_PowerTool::SetHeld(bool bHeld)
{
	const bool bDown = bHeld && MayRun();
	if (bDown != bHeldDown)
	{
		bHeldDown = bDown;
		Server_SetRunning(bDown);
	}
}

void UCOMP_PowerTool::Server_SetRunning_Implementation(bool bRun)
{
	// Who: the owner. How often: 8 changes a second (burst 6); off always counts. Every start has to warm up again,
	// so switching on and off never works faster than holding the button.
	const double Now = GetWorld()->GetTimeSeconds();
	SwitchBudget = FMath::Min(6.f, SwitchBudget + static_cast<float>(Now - LastSwitch) * 8.f);
	LastSwitch = Now;
	if (bRun && (!MayRun() || SwitchBudget < 1.f))
	{
		return;
	}
	SwitchBudget = FMath::Max(0.f, SwitchBudget - 1.f);
	if (bRun && !bRunning)
	{
		NextStep = FMath::Max(NextStep, Now + WarmUp);
	}
	if (bRunning != bRun)
	{
		bRunning = bRun;
		ServerSwitched(bRun, Now);
	}
}

void UCOMP_PowerTool::OnEquipChanged()
{
	const bool bHad = bTakenOut;
	bTakenOut = Prisoner()->GetEquippedToolSlot() == GetSlot();
	if (bHad != bTakenOut)
	{
		OnTakenOut(bTakenOut);
	}
	if (bTakenOut)
	{
		if (!bHad)
		{
			Raised = 0.f;
			SetComponentTickEnabled(true);
		}
		return;
	}
	bHeldDown = false;
	if (GetOwner()->HasAuthority())
	{
		bRunning = false;
	}
}

bool UCOMP_PowerTool::Look(FHitResult& OutHit) const
{
	const ACH_Prisoner* Me = Prisoner();
	if (!Me->FirstPersonCamera || !GetWorld())
	{
		return false;
	}
	const FVector Start = Me->FirstPersonCamera->GetComponentLocation() - GetEyeLean();
	const FRotator Aim = Me->GetController() ? Me->GetControlRotation() : Me->GetBaseAimRotation();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PowerTool), false, Me);
	ACaveOddity::IgnoreLoot(GetWorld(), Params);
	return GetWorld()->LineTraceSingleByChannel(OutHit, Start, Start + Aim.Vector() * ToolSight, ECC_Visibility, Params);
}

void UCOMP_PowerTool::Tell(const TCHAR* What, double Now)
{
	if (Now < NextTell)
	{
		return;
	}
	NextTell = Now + 5.0;
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(What), ENotifySeverity::Warning);
	}
}

void UCOMP_PowerTool::ServerStep(double Now, bool bInHand)
{
	if (bRunning)
	{
		if (!MayRun())
		{
			bRunning = false;
		}
		else if (Now >= NextStep)
		{
			Work(Now);
		}
	}
	if (bInHand && !IsOwned())
	{
		Prisoner()->GetToolsComponent()->Server_EquipToolSlot(0); // it was only lent by the cheat
	}
}

void UCOMP_PowerTool::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ACH_Prisoner* Me = Prisoner();
	Clock += DeltaTime;

	if (bHeldDown)
	{
		// A window that opens takes the mouse away, and the button's end with it
		const APlayerController* PC = Cast<APlayerController>(Me->GetController());
		if (!MayRun() || (PC && PC->bShowMouseCursor))
		{
			SetHeld(false);
		}
	}
	const bool bInHand = Me->GetEquippedToolSlot() == GetSlot();
	if (Me->HasAuthority() && GetWorld()->IsGameWorld())
	{
		ServerStep(GetWorld()->GetTimeSeconds(), bInHand);
	}

	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateFeel(DeltaTime);
		UpdateSound(DeltaTime);
		const UStaticMeshComponent* Tool = Me->EquippedToolMesh;
		bool bSee = bInHand && Tool && Tool->IsVisible();
		if (bSee && !Me->IsLocallyControlled())
		{
			const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
			FVector Eye = Me->GetActorLocation();
			FRotator Turn;
			if (Viewer)
			{
				Viewer->GetPlayerViewPoint(Eye, Turn);
			}
			bSee = FVector::DistSquared(Eye, Me->GetActorLocation()) < FMath::Square(ToolFarAway);
		}
		ShowParts(bSee);
		if (bSee)
		{
			UpdateSeen(DeltaTime, Tool->GetComponentTransform());
		}
	}
	if (!bInHand && Spin <= 0.f)
	{
		SetComponentTickEnabled(false);
	}
}

// =====================================================================================================================
// Looks and sound, on every machine for itself
// =====================================================================================================================

UStaticMeshComponent* UCOMP_PowerTool::AddPart(UStaticMesh* Mesh, const FTransform& At, bool bFollows)
{
	ACH_Prisoner* Me = Prisoner();
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Me, NAME_None, RF_Transient);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(false);
	C->SetupAttachment(Me->EquippedToolMesh);
	C->SetRelativeTransform(At);
	C->RegisterComponent();
	if (bFollows)
	{
		AddPart(C);
	}
	return C;
}

void UCOMP_PowerTool::MakeParts()
{
	ACH_Prisoner* Me = Prisoner();
	auto Loop = [&](USoundBase* Sound)
	{
		UAudioComponent* A = NewObject<UAudioComponent>(Me, NAME_None, RF_Transient);
		A->bAutoActivate = false;
		A->SetSound(Sound);
		A->AttenuationSettings = Hearing;
		A->SetupAttachment(Me->EquippedToolMesh);
		A->RegisterComponent();
		return A;
	};
	Motor = Loop(MotorLoop);
	LoadSound = Loop(LoadLoop);
}

void UCOMP_PowerTool::ShowParts(bool bShow)
{
	if (bShow && !bPartsMade)
	{
		bPartsMade = true;
		MakeParts();
		bShown = false;
	}
	if (bShow == bShown || !bPartsMade)
	{
		return;
	}
	bShown = bShow;
	for (UPrimitiveComponent* C : Parts)
	{
		C->SetVisibility(bShow);
	}
	if (!bShow)
	{
		LightMachine(false);
	}
}

void UCOMP_PowerTool::LightMachine(bool bOn)
{
	ACH_Prisoner* Me = Prisoner();
	if (bOn && !MachineLight)
	{
		MachineLight = NewObject<UPointLightComponent>(Me, NAME_None, RF_Transient);
		MachineLight->SetMobility(EComponentMobility::Movable);
		MachineLight->SetupAttachment(Me->FirstPersonCamera);
		MachineLight->SetRelativeLocation(FVector(2.0, -6.0, 8.0));
		MachineLight->SetUseInverseSquaredFalloff(false);
		MachineLight->SetLightFalloffExponent(2.f);
		MachineLight->SetIntensity(MachineBrightness);
		MachineLight->SetAttenuationRadius(110.f);
		MachineLight->SetLightColor(FLinearColor(1.0f, 0.92f, 0.74f));
		MachineLight->SetCastShadows(false);
		MachineLight->SetLightingChannels(false, true, false);
		MachineLight->SetVisibility(false);
		MachineLight->RegisterComponent();
	}
	if (!MachineLight || MachineLight->GetVisibleFlag() == bOn)
	{
		return;
	}
	MachineLight->SetVisibility(bOn);
	auto Lit = [bOn](UPrimitiveComponent* C)
	{
		if (C)
		{
			C->SetLightingChannels(true, bOn, false);
		}
	};
	Lit(Me->EquippedToolMesh);
	Lit(Me->FirstPersonHands);
	for (UPrimitiveComponent* C : Parts)
	{
		Lit(C);
	}
}

void UCOMP_PowerTool::UpdateFeel(float DeltaSeconds)
{
	const ACH_Prisoner* Me = Prisoner();
	const bool bOn = IsOn();
	LightMachine(bShown && Me->IsLocallyControlled() && (Me->GetToolsComponent()->IsFlashlightLit() || !GetWorld()->IsGameWorld()));
	Raised = FMath::Min(1.f, Raised + DeltaSeconds / 0.35f);
	Spin = FMath::FInterpConstantTo(Spin, bOn ? 1.f : 0.f, DeltaSeconds, bOn ? 1.f / WarmUp : 1.f / RunDown);
}

void UCOMP_PowerTool::UpdateSound(float DeltaSeconds)
{
	if (!GetWorld()->IsGameWorld())
	{
		return;
	}
	const bool bOn = IsOn();
	if (bOn && !bPartsMade)
	{
		ShowParts(true); // TickComponent settles in this frame whether they are seen
	}
	if (!Motor)
	{
		return;
	}
	if (bOn != bWasOn)
	{
		bWasOn = bOn;
		if (USoundBase* Once = bOn ? StartSound : StopSound)
		{
			UGameplayStatics::SpawnSoundAttached(Once, Prisoner()->EquippedToolMesh, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 0.55f, 1.f, 0.f, Hearing);
		}
		if (bOn)
		{
			Motor->FadeIn(WarmUp);
			LoadSound->FadeIn(0.1f);
		}
		else
		{
			Motor->FadeOut(0.3f, 0.f);
			LoadSound->FadeOut(0.2f, 0.f);
		}
	}
	if (bOn)
	{
		TuneSound();
	}
}

FTransform UCOMP_PowerTool::GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const
{
	// Comes up from below when it is taken out
	const float Down = 1.f - FMath::SmoothStep(0.f, 1.f, Raised);
	FVector Move = FVector(-5.0, 4.0, -26.0) * Down;
	FRotator Turn(-24.f * Down, 0.f, 10.f * Down);
	if (Spin > 0.f)
	{
		AddViewMotion(Move, Turn);
	}
	return FTransform(Rot + Turn, Loc + Move, FVector(Scale));
}

void UCOMP_PowerTool::AddViewMotion(FVector& Move, FRotator& Turn) const
{
	// Leant into it, trembling; each jerk pulls it at what it works on and the arms take it back
	const FVector Shiver = URYTactileFX::Tremor(Clock * 1.7f, Spin * (0.10f + 0.12f * Load), 1.f);
	const FVector Slow = URYTactileFX::Tremor(Clock * 0.10f, Spin * 0.35f, 2.f);
	Move += FVector(2.0 * Spin + 1.5 * Tug * Load, -0.8 * Spin, 0.6 * Spin) + Shiver + Slow;
	Turn += FRotator(1.5f * Spin - 1.6f * Tug * Load + 2.0f * static_cast<float>(Shiver.Z), -1.2f * Spin + 2.0f * static_cast<float>(Shiver.Y), 3.0f * static_cast<float>(Shiver.X) + 0.8f * static_cast<float>(Slow.Y));
}

FString UCOMP_PowerTool::Debug_Picture(bool bOn, float Seconds, float Pitch, bool bWork)
{
	ACH_Prisoner* Me = Prisoner();
	UWorld* World = GetWorld();
	if (!Me || !World || World->IsGameWorld())
	{
		return FString();
	}
	Debug_Own();
	const float Dt = 1.f / 60.f;
	const FRotator Aim(Pitch, Me->GetActorRotation().Yaw, 0.f);
	if (Me->Controller)
	{
		Me->Controller->SetControlRotation(Aim);
		Me->FirstPersonCamera->SetWorldRotation(Aim);
	}
	else
	{
		Me->SetRemoteViewPitch(Pitch); // seen by the others
	}
	Me->GetToolsComponent()->Debug_Equip(GetSlot());
	bHeldDown = bRunning = bOn;
	NextStep = Clock + WarmUp;
	const int32 Steps = FMath::Max(1, FMath::RoundToInt(Seconds / Dt));
	double Cost = 0.0, Worst = 0.0;
	// The body as the others see it, unless the picture has put it into a clip of its own
	USkeletalMeshComponent* Body = Me->GetMesh();
	const bool bBody = !Me->Controller && Body->GetAnimationMode() == EAnimationMode::AnimationBlueprint && Body->GetAnimInstance();
	for (int32 i = 0; i < Steps; ++i)
	{
		bRunning = bOn;
		if (bBody)
		{
			Body->TickAnimation(Dt, false);
			Body->RefreshBoneTransforms();
		}
		if (Me->Controller)
		{
			Me->UpdateCrouchCamera(Dt);
		}
		Me->GetToolsComponent()->TickComponent(Dt, LEVELTICK_All, nullptr);
		const double Start = FPlatformTime::Seconds();
		if (bWork)
		{
			ServerStep(Clock, true); // the world's clock stands still here
		}
		TickComponent(Dt, LEVELTICK_All, nullptr);
		const double Took = FPlatformTime::Seconds() - Start;
		Cost += Took;
		Worst = FMath::Max(Worst, Took);
	}
	if (Me->Controller && Me->FirstPersonHands)
	{
		Me->FirstPersonHands->SetOnlyOwnerSee(false);
	}
	return FString::Printf(TEXT("own %d shown %d spin %.2f load %.2f %s, %.3f ms a frame, worst %.2f"), Me->IsLocallyControlled(), bShown, Spin, Load, *Debug_Say(), 1000.0 * Cost / Steps, 1000.0 * Worst);
}
