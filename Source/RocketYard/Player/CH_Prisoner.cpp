#include "Player/CH_Prisoner.h"
#include "Audio/RYVolumes.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/RollingLog.h"
#include "Activities/SlotMachine.h"
#include "Activities/ClubStage.h"
#include "Activities/Instrument.h"
#include "Activities/ShipSeats.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Activities/SeatedGameTable.h"
#include "Escape/RocketChair.h"
#include "Player/RYPrisonerMovementComponent.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/RYCameraManager.h"
#include "Player/COMP_Stamina.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_ChainSaw.h"
#include "Player/COMP_FishingNet.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_SeaJunk.h"
#include "Sports/COMP_Sports.h"
#include "Sports/HoopFlight.h"
#include "Player/COMP_SoilVacuum.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/COMP_ProximityVoice.h"
#include "Player/ItemPickupActor.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Core/InteractableInterface.h"
#include "EngineUtils.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYLookTypes.h"
#include "Engine/DataTable.h"
#include "Core/PC_PrisonerController.h"
#include "Tactile/RYTactileComponent.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Misc/ConfigCacheIni.h"
#include "AudioDevice.h"
#include "Net/VoiceConfig.h"
#include "Sound/SoundAttenuation.h"
#include "UI/PC_PrisonerController_K2.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/FarmCropPlot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/CapsuleComponent.h"
#include "Audio/COMP_Footsteps.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/ABP_Prisoner.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputCoreTypes.h"
#include "HAL/IConsoleManager.h"

#if !UE_BUILD_SHIPPING
static TAutoConsoleVariable<int32> CVarDevStarterKit(
	TEXT("ry.DevStarterKit"),
	0,
	TEXT("1 = each prisoner spawns with the dev starter kit (100 Wood, 100 MetalSupport, 100 Tallow, 500 coins). Server only; not in Shipping."),
	ECVF_Default);
#endif
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"

namespace
{
	// The chest bone the white inmate card sits on
	const FName ChestCardBone(TEXT("Spine1"));

	// Knocked-down body timing (ABP_Prisoner plays fall -> lie -> get up from these flags)
	constexpr float TaseFallSeconds = 0.8f;
	constexpr float GetUpSeconds = 1.2f;
}

ACH_Prisoner::ACH_Prisoner(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<URYPrisonerMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = WalkSpeed;
		// F3-09: movement feel
		MoveComp->AirControl = AirControlAmount;
		MoveComp->JumpZVelocity = JumpVelocity;
		MoveComp->NavAgentProps.bCanCrouch = true;
		MoveComp->SetCrouchedHalfHeight(CrouchedHalfHeight);
		MoveComp->MaxWalkSpeedCrouched = CrouchSpeed;
	}

	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(GetCapsuleComponent());
	FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f));
	FirstPersonCamera->bUsePawnControlRotation = true;
	FirstPersonCamera->SetAutoActivate(true);

	ThirdPersonBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("ThirdPersonBoom"));
	ThirdPersonBoom->SetupAttachment(GetCapsuleComponent());
	ThirdPersonBoom->SetRelativeLocation(FVector(0.f, 0.f, 48.f));
	ThirdPersonBoom->TargetArmLength = 320.f;
	ThirdPersonBoom->SocketOffset = FVector(0.f, 48.f, 32.f);
	ThirdPersonBoom->bUsePawnControlRotation = true;
	ThirdPersonBoom->bDoCollisionTest = true;
	ThirdPersonBoom->ProbeSize = 14.f;

	ThirdPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ThirdPersonCamera"));
	ThirdPersonCamera->SetupAttachment(ThirdPersonBoom, USpringArmComponent::SocketName);
	ThirdPersonCamera->bUsePawnControlRotation = false;
	ThirdPersonCamera->SetAutoActivate(false);

	StashComponent = CreateDefaultSubobject<UCOMP_PrisonerStash>(TEXT("StashComponent"));
	StaminaComponent = CreateDefaultSubobject<UCOMP_Stamina>(TEXT("StaminaComponent"));
	ToolsComponent = CreateDefaultSubobject<UCOMP_PrisonerTools>(TEXT("ToolsComponent"));
	VacuumComponent = CreateDefaultSubobject<UCOMP_SoilVacuum>(TEXT("VacuumComponent"));
	SawComponent = CreateDefaultSubobject<UCOMP_ChainSaw>(TEXT("SawComponent"));
	NetComponent = CreateDefaultSubobject<UCOMP_FishingNet>(TEXT("NetComponent"));
	SmokingComponent = CreateDefaultSubobject<UCOMP_Smoking>(TEXT("SmokingComponent")); // G-126
	JunkComponent = CreateDefaultSubobject<UCOMP_SeaJunk>(TEXT("JunkComponent")); // G-165
	SportsComponent = CreateDefaultSubobject<UCOMP_Sports>(TEXT("SportsComponent")); // G-179
	CarryComponent = CreateDefaultSubobject<UCOMP_PrisonerCarry>(TEXT("CarryComponent"));
	InteractionComponent = CreateDefaultSubobject<UCOMP_PrisonerInteraction>(TEXT("InteractionComponent"));
	VoiceComponent = CreateDefaultSubobject<UCOMP_ProximityVoice>(TEXT("VoiceComponent"));
	FootstepsComponent = CreateDefaultSubobject<UCOMP_Footsteps>(TEXT("FootstepsComponent"));
	TactileComponent = CreateDefaultSubobject<URYTactileComponent>(TEXT("TactileComponent"));
	WatchComponent = CreateDefaultSubobject<UCOMP_PrisonerWatch>(TEXT("WatchComponent"));

	CarryAttachPoint = CreateDefaultSubobject<USceneComponent>(TEXT("CarryAttachPoint"));
	CarryAttachPoint->SetupAttachment(FirstPersonCamera);
	CarryAttachPoint->SetRelativeLocation(FVector(90.f, 0.f, -20.f));

	EquippedToolMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EquippedToolMesh"));
	EquippedToolMesh->SetupAttachment(FirstPersonCamera);
	EquippedToolMesh->SetRelativeLocation(FVector(46.f, 22.f, -26.f));
	EquippedToolMesh->SetRelativeRotation(FRotator(12.f, -15.f, 0.f));
	EquippedToolMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EquippedToolMesh->SetCastShadow(false);

	ToolReelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ToolReelMesh"));
	ToolReelMesh->SetupAttachment(EquippedToolMesh);
	ToolReelMesh->SetRelativeLocation(UCOMP_PrisonerTools::ReelPlace);
	ToolReelMesh->SetRelativeRotation(FRotator::ZeroRotator);
	ToolReelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ToolReelMesh->SetCastShadow(false);
	ToolReelMesh->SetVisibility(false);

	ToolHooksMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ToolHooksMesh"));
	ToolHooksMesh->SetupAttachment(EquippedToolMesh);
	ToolHooksMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ToolHooksMesh->SetCastShadow(false);
	ToolHooksMesh->SetVisibility(false);

	FirstPersonArmMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FirstPersonArmMesh"));
	FirstPersonArmMesh->SetupAttachment(FirstPersonCamera);
	FirstPersonArmMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FirstPersonArmMesh->SetCastShadow(false);
	FirstPersonArmMesh->SetOnlyOwnerSee(true);
	FirstPersonArmMesh->SetVisibility(false);

	FirstPersonHands = CreateDefaultSubobject<URYFirstPersonHands>(TEXT("FirstPersonHands"));
	FirstPersonHands->SetupAttachment(FirstPersonCamera);

	FlashlightBeam = CreateDefaultSubobject<USpotLightComponent>(TEXT("FlashlightBeam"));
	FlashlightBeam->SetupAttachment(FirstPersonCamera);
	FlashlightBeam->SetRelativeLocation(FVector(20.f, 0.f, 10.f)); // forehead headlamp position
	FlashlightBeam->SetUseInverseSquaredFalloff(false); // G-69: even light, see FlashlightBrightness
	FlashlightBeam->SetLightFalloffExponent(UCOMP_PrisonerTools::FlashlightFalloff);
	FlashlightBeam->SetIntensity(UCOMP_PrisonerTools::FlashlightBrightness);
	FlashlightBeam->SetAttenuationRadius(UCOMP_PrisonerTools::FlashlightRadius);
	FlashlightBeam->SetInnerConeAngle(18.f);
	FlashlightBeam->SetOuterConeAngle(36.f);
	FlashlightBeam->SetLightColor(FLinearColor(1.0f, 0.92f, 0.74f));
	// G-69: no shadows, the own beam neither: the player's unseen body swings through it while he runs, the light went down to a
	// sixth and came back with every step. The lamp sits at the eyes, so the shadows it would cast are out of his sight anyway.
	FlashlightBeam->SetCastShadows(false);
	FlashlightBeam->SetVisibility(false);

	HeadlampMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HeadlampMesh"));
	HeadlampMesh->SetupAttachment(GetMesh(), FName(TEXT("Head")));
	HeadlampMesh->SetAbsolute(false, false, true);
	HeadlampMesh->SetWorldScale3D(FVector::OneVector);
	HeadlampMesh->SetRelativeLocation(FVector(-0.033091f, -0.400387f, 0.078605f));
	HeadlampMesh->SetRelativeRotation(FRotator(-19.294441f, -20.706321f, -81.428885f));
	HeadlampMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HeadlampMesh->SetCastShadow(false);
	HeadlampMesh->SetOwnerNoSee(true);
	HeadlampMesh->SetStaticMesh(UCOMP_PrisonerTools::GetToolMesh(UCOMP_PrisonerTools::Lamp, 1));
	HeadlampMesh->SetDefaultCustomPrimitiveDataFloat(0, 1.f); // dark until it is switched on

	ProximityVOIPTalker = CreateDefaultSubobject<UVOIPTalker>(TEXT("ProximityVOIPTalker"));
	AvatarComponent = CreateDefaultSubobject<UCOMP_Avatar>(TEXT("AvatarComponent")); // G-161

	if (USkeletalMeshComponent* CharMesh = GetMesh())
	{
		CharMesh->SetRelativeLocation(FVector(0.f, 0.f, -88.f));
		CharMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
		CharMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		CharMesh->AnimClass = UABP_Prisoner::StaticClass();
		CharMesh->SetOwnerNoSee(true);
		CharMesh->bCastHiddenShadow = true;

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> PrisonerMeshFinder(TEXT("/Game/Art/Characters/Rigged/SK_Prisoner_V3_Clean.SK_Prisoner_V3_Clean"));
		if (PrisonerMeshFinder.Succeeded())
		{
			CharMesh->SetSkeletalMesh(PrisonerMeshFinder.Object);
		}
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> PrisonerMatFinder(TEXT("/Game/Art/Characters/Rigged/M_SK_Prisoner_V3.M_SK_Prisoner_V3"));
		if (PrisonerMatFinder.Succeeded())
		{
			CharMesh->SetMaterial(0, PrisonerMatFinder.Object);
		}

		static ConstructorHelpers::FObjectFinder<UDataTable> LooksFinder(TEXT("/Game/Data/DT_CharacterLooks.DT_CharacterLooks"));
		LooksTable = LooksFinder.Object;

		ChestCardText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("ChestCardText"));
		ChestCardText->SetupAttachment(CharMesh, ChestCardBone);
		ChestCardText->SetHorizontalAlignment(EHTA_Center);
		ChestCardText->SetVerticalAlignment(EVRTA_TextCenter);
		ChestCardText->SetWorldSize(2.6f);
		ChestCardText->SetTextRenderColor(FColor::Black);
		ChestCardText->SetText(FText::GetEmpty());
		ChestCardText->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		ChestCardText->SetCastShadow(false);
		ChestCardText->SetOwnerNoSee(true);
	}

}

UCOMP_PowerTool* ACH_Prisoner::GetPowerTool(int32 ToolSlot) const
{
	return ToolSlot == UCOMP_SoilVacuum::ToolSlot ? static_cast<UCOMP_PowerTool*>(VacuumComponent)
		: ToolSlot == UCOMP_ChainSaw::ToolSlot ? static_cast<UCOMP_PowerTool*>(SawComponent)
		: ToolSlot == UCOMP_FishingNet::ToolSlot ? static_cast<UCOMP_PowerTool*>(NetComponent) : nullptr;
}

void ACH_Prisoner::BeginPlay()
{
	Super::BeginPlay();
	AItemPickupActor::PreloadAuthoredMeshes(); // F7-08: drop meshes load with the map, not on the first drop

	// The Blueprint child may still carry the old single-clip setup: the native graph drives every pose
	if (USkeletalMeshComponent* CharMesh = GetMesh())
	{
		if (CharMesh->GetAnimationMode() != EAnimationMode::AnimationBlueprint || CharMesh->GetAnimClass() != UABP_Prisoner::StaticClass())
		{
			CharMesh->SetAnimInstanceClass(UABP_Prisoner::StaticClass());
		}
	}

	EnsureFallbackInputSetup();
	ApplyDefaultInputMappingContext();
	ApplyCameraPerspective();
	ToolsComponent->RefreshEquippedToolVisuals();
	ApplyLook();

	// Load saved client MouseSensitivity, MasterVolume & OpenMic from GameUserSettings.ini
	if (GConfig)
	{
		float SavedSens = 1.0f;
		if (GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MouseSensitivity"), SavedSens, GGameUserSettingsIni))
		{
			MouseSensitivity = FMath::Clamp(SavedSens, 0.2f, 2.5f);
		}
		GConfig->GetBool(TEXT("/Script/RocketYard.Settings"), TEXT("InvertMouseY"), bInvertMouseY, GGameUserSettingsIni);
		RYVolumes::HearSaved(GetWorld()); // G-245
	}

	VoiceComponent->RestoreSavedOpenMic();

	// Ensure cave streaming sublevel loads immediately if spawning inside the cave (e.g. Alt+P in editor)
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<ACaveEntrancePortalActor> It(World); It; ++It)
		{
			if (*It)
			{
				It->EnsureInteriorLoadedForPrisoner(this);
			}
		}
	}

#if !UE_BUILD_SHIPPING
	// DEV STARTER KIT (100 Wood, 100 MetalSupport, 100 Tallow, $500): off by default so the real
	// economy is what gets tested. Turn on with "ry.DevStarterKit 1" before the prisoners spawn.
	if (HasAuthority() && StashComponent && CVarDevStarterKit.GetValueOnGameThread() > 0)
	{
		auto GrantDevItem = [this](const TCHAR* Id, const TCHAR* Name, int32 Qty)
		{
			FInventoryItemData Item;
			Item.ItemId = FName(Id);
			Item.DisplayName = FText::FromString(Name);
			Item.Category = EItemCategory::LegalQuota;
			Item.BaseValue = 10;
			Item.Quantity = Qty;
			StashComponent->AddLegalItem(Item);
		};
		GrantDevItem(TEXT("Wood"), TEXT("Odun"), 100);
		GrantDevItem(TEXT("MetalSupport"), TEXT("Metal Destek"), 100);
		GrantDevItem(TEXT("Tallow"), TEXT("İç Yağı"), 100);
		StashComponent->PersonalBlackMarketCoins = FMath::Max(StashComponent->PersonalBlackMarketCoins, 500);
	}
#endif
}

void ACH_Prisoner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// F5-05: keep the body in its seat. A late network position update can otherwise shift it on the seat.
	if (IsValid(SeatState.Seat))
	{
		if (!bSeatApplied || GetRootComponent()->GetAttachParent() != SeatState.Seat)
		{
			ApplySeatState();
		}
		const FVector SeatSpot(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f);
		if (!GetRootComponent()->GetRelativeLocation().Equals(SeatSpot, 1.f) || !GetRootComponent()->GetRelativeRotation().IsNearlyZero(0.5f))
		{
			SetActorRelativeLocation(SeatSpot);
			SetActorRelativeRotation(FRotator::ZeroRotator);
		}
		TickSeatLook();
		// G-47: lying / sitting low, the eyes go down with the head (on the server too: [E] looks along this camera)
		const ADormFixture* Fixture = ADormFixture::SatOn(this);
		const bool bInTuktuk = ATuktuk::RiddenBy(this) != nullptr; // G-79: below its roof
		const ASeatedGameTable* GameTable = ASeatedGameTable::SatOn(this); // G-08, G-109
		const bool bAtClub = AClubStage::SatOn(this) != nullptr; // G-100
		const bool bOnShipSeat = AShipSeats::SatOn(this) != nullptr; // G-330
		const bool bAtPiano = ARYInstrument::SatOn(this) != nullptr; // G-333
		const bool bAtSlot = ASlotMachine::SatOn(this) != nullptr; // G-365
		const bool bOnLog = ARollingLog::RiddenBy(this) != nullptr; // G-361: from a little behind, or he would not see it turn below him
		if ((Fixture || bInTuktuk || GameTable || bAtClub || bOnShipSeat || bAtPiano || bAtSlot || bOnLog) && FirstPersonCamera && TaseCameraAlpha < 0.01f)
		{
			bDormEye = true;
			const FVector Eye = (Fixture ? Fixture->GetSeatEye() : bOnLog ? ARollingLog::GetSeatEye() : bAtClub ? AClubStage::GetSeatEye(this) : bOnShipSeat ? AShipSeats::GetSeatEye(this) : bAtPiano ? ARYInstrument::GetSeatEye() : bAtSlot ? ASlotMachine::GetSeatEye() : GameTable ? GameTable->GetSeatEye() : ATuktuk::GetSeatEye()) - SeatSpot;
			FirstPersonCamera->SetRelativeLocation(FMath::VInterpTo(FirstPersonCamera->GetRelativeLocation(), Eye, DeltaSeconds, 7.f));
		}
		const AGymStation* Gym = AGymStation::SatOn(this); // G-124
		if (Gym && FirstPersonCamera && TaseCameraAlpha < 0.01f)
		{
			// With the hands on the bar, not behind them: only the way from where he stood is blended away
			bDormEye = true;
			if (IsLocallyControlled() && GetController())
			{
				if (!bGymEye)
				{
					// G-148: the controller ticks before the movement and that before the body, but on a seat the movement does not tick. Turning the view
					// (and the capsule with it) after the eyes are placed would swing them round the bar
					AddTickPrerequisiteActor(GetController());
				}
				const FRotator View = GetController()->GetControlRotation();
				if (const FRotator Limited = Gym->LimitView(View); !Limited.Equals(View, 0.01f))
				{
					GetController()->SetControlRotation(Limited);
				}
			}
			// Placed in the seat, not on the capsule: the half degree that may be left of its turn would be seen on hands this near
			const FTransform SeatAt = SeatState.Seat->GetComponentTransform();
			const FVector Eye = Gym->GetSeatEye();
			if (!bGymEye)
			{
				GymEyeOff = SeatAt.InverseTransformPosition(FirstPersonCamera->GetComponentLocation()) - Eye;
			}
			GymEyeOff *= FMath::Exp(-7.f * DeltaSeconds);
			FirstPersonCamera->SetWorldLocation(SeatAt.TransformPosition(Eye + GymEyeOff));
		}
		bGymEye = Gym != nullptr;
	}
	else if (bSeatApplied)
	{
		// G-21: the seat went away without a replicated "stand up" yet (its actor destroyed first): stand up here
		if (HasAuthority())
		{
			LeaveSeat(); // G-110: a guest is told where that is
		}
		else
		{
			ApplySeatState();
		}
	}

	// G-47: up from the dorm bed / toilet: the eyes are back at standing height (a knockdown ends there by itself)
	if (bDormEye && !ADormFixture::SatOn(this) && !ATuktuk::RiddenBy(this) && !ASeatedGameTable::SatOn(this) && !AClubStage::SatOn(this) && !AGymStation::SatOn(this) && !AShipSeats::SatOn(this) && !ARYInstrument::SatOn(this) && !ASlotMachine::SatOn(this) && !ARollingLog::RiddenBy(this) && TaseCameraAlpha < 0.01f)
	{
		bDormEye = bGymEye = false;
		if (FirstPersonCamera)
		{
			FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f));
		}
	}

	if (HasAuthority() && StashComponent)
	{
		StashComponent->TickOxygen(DeltaSeconds);
	}

	// Through a hole in the map: the map's KillZ is far too deep to ever end the fall
	if (HasAuthority() && GetActorLocation().Z < -5000.f && !IsAdminSpectating())
	{
		WakeUpInDorm();
	}

	if (HasAuthority() && bIsTased)
	{
		TaseStunTimer -= DeltaSeconds;
		bGettingUp = TaseStunTimer <= GetUpSeconds && !bArrestPending;
		if (TaseStunTimer <= 0.f)
		{
			FinishKnockdown();
		}
	}

	UpdateCrouchCamera(DeltaSeconds);

	// Smoothly drop camera to ground with electric shake when tased, then stand back up
	const bool bOnGround = bIsTased && !bGettingUp;
	const float TargetTaseAlpha = bOnGround ? 1.f : 0.f;
	if (!FMath::IsNearlyEqual(TaseCameraAlpha, TargetTaseAlpha, 0.001f) || bOnGround)
	{
		TaseCameraAlpha = FMath::FInterpTo(TaseCameraAlpha, TargetTaseAlpha, DeltaSeconds, bOnGround ? 10.f : 4.f);
		if (FirstPersonCamera)
		{
			const float TimeSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			const float Jitter = bOnGround ? (FMath::Sin(TimeSec * 52.f) * 3.8f) : 0.f;
			const float CamZ = FMath::Lerp(64.f, -55.f, TaseCameraAlpha);
			// G-73: knocked down behind a mine cart he falls from where he leant
			FirstPersonCamera->SetRelativeLocation(FVector(0.f, Jitter * 0.5f, CamZ) + ToolsComponent->GetPushLean() * (1.f - TaseCameraAlpha));
			// Control rotation overrides the component's own, so the tilt only shows while that is off
			FirstPersonCamera->bUsePawnControlRotation = TaseCameraAlpha < 0.01f;
			FRotator LyingView = GetControlRotation();
			LyingView.Roll = 52.f * TaseCameraAlpha + Jitter;
			FirstPersonCamera->SetWorldRotation(LyingView);
		}
	}

	if (IsAdminFlying() && !bIsTased && IsLocallyControlled())
	{
		if (const APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			const float Climb = (PC->IsInputKeyDown(EKeys::SpaceBar) ? 1.f : 0.f) - (PC->IsInputKeyDown(EKeys::LeftControl) ? 1.f : 0.f);
			AddMovementInput(FVector::UpVector, Climb);
		}
	}
}

void ACH_Prisoner::SyncStaminaMirror(float NewCurrentStamina, bool bNewExhausted)
{
	CurrentStamina = NewCurrentStamina;
	(void)bNewExhausted;
}

float ACH_Prisoner::GetStaminaPercent() const
{
	return StaminaComponent ? StaminaComponent->GetStaminaPercent() : 1.f;
}

bool ACH_Prisoner::IsStaminaExhausted() const
{
	return StaminaComponent ? StaminaComponent->IsExhausted() : false;
}

void ACH_Prisoner::Jump()
{
	if (TactileComponent && TactileComponent->LocalKey(EKeys::SpaceBar))
	{
		return; // G-168: at a game table the key has another meaning
	}
	if (ABrakeCart::RiddenBy(this))
	{
		InteractionComponent->Server_LeaveCart(); // G-45
		return;
	}
	if (AHoopFlight::Of(this))
	{
		SportsComponent->Server_EndPose(); // G-179
		return;
	}
	if (ATuktuk::RiddenBy(this))
	{
		InteractionComponent->Server_LeaveTuktuk(); // G-79
		return;
	}
	if (ARollingLog::RiddenBy(this))
	{
		InteractionComponent->Server_LeaveLog(); // G-361
		return;
	}
	if (ADormFixture::SatOn(this) || ARocketChair::SatOn(this) || AClubStage::SatOn(this) || AGymStation::SatOn(this) || AShipSeats::SatOn(this))
	{
		InteractionComponent->Server_LeaveDormSeat(); // G-47, G-53, G-100, G-124
		return;
	}
	if (IsAdminFlying() || bIsTased)
	{
		return; // Space climbs while flying; no jumping while tased
	}
	if (StaminaComponent && !StaminaComponent->CanJump())
	{
		// G-174: say why Space does nothing
		const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()); PC && IsLocallyControlled() && Now - LastTiredHint > 3.0)
		{
			LastTiredHint = Now;
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Zıplayacak gücün kalmadı, biraz soluklan.")), ENotifySeverity::Warning);
		}
		return;
	}
	Super::Jump();
}

bool ACH_Prisoner::CanJumpInternal_Implementation() const
{
	if (bIsTased)
	{
		return false;
	}
	if (StaminaComponent && !StaminaComponent->CanJump())
	{
		return false;
	}
	if (Super::CanJumpInternal_Implementation())
	{
		return true;
	}
	// F3-09 coyote time: just walked off an edge without jumping. CheckJumpInput already counted this as a jump
	// (JumpCurrentCount 1 while falling), so one more is not allowed by the base rule.
	const UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (const URYPrisonerMovementComponent* Walk = Cast<URYPrisonerMovementComponent>(MoveComp); Walk && Walk->IsHeldUp() && !bIsCrouched && !Walk->bWantsToCrouch)
	{
		return true; // G-174: wedged, whatever the count of jumps says: it is only set back on a floor
	}
	if (!MoveComp || !MoveComp->IsFalling() || bWasJumping || JumpCurrentCount > 1 || bIsCrouched)
	{
		return false;
	}
	// The server replays the client's moves in bunches, so it allows a little more than the client does
	const double Window = CoyoteTime + (IsLocallyControlled() ? 0.0 : 0.1);
	return GetWorld() && GetWorld()->GetTimeSeconds() - LeftGroundTime <= Window;
}

void ACH_Prisoner::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	LeftGroundTime = -100.0;
	if (StaminaComponent && (HasAuthority() || IsLocallyControlled()) && !bClientUpdating) // G-174: a jump played again after a correction is paid already
	{
		StaminaComponent->TryConsumeJump();
	}
	if (HasAuthority() && JunkComponent)
	{
		JunkComponent->NoteJump(); // G-165: shakes the teeth off his trouser leg
	}
}

void ACH_Prisoner::PlayOneShot(UAnimSequence* Anim, float PlayRate)
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (!CharMesh || !Anim || bIsTased)
	{
		return;
	}
	if (URYCharacterAnimInstance* AnimInstance = Cast<URYCharacterAnimInstance>(CharMesh->GetAnimInstance()))
	{
		AnimInstance->PlayUpperBody(Anim, 0.08f, 0.15f, PlayRate);
	}
}

void ACH_Prisoner::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	VoiceComponent->SetupProximityVoice();

	if (AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr)
	{
		PrisonerNumber = GM->GetPrisonerNumber(GetPlayerState());
		const int32 Presets = FRYAvatarTables::PresetsOf(TEXT("Prisoner")).Num();
		LookIndex = GM->GetPrisonerLook(GetPlayerState(), Presets > 0 ? Presets : FRYCharacterLookRow::Count(LooksTable, TEXT("Prisoner")));
		// G-161: his own look when his machine has already sent it (Server_SetAvatar), else one of the ready-made ones
		const APS_Prisoner* PS = GetPlayerState<APS_Prisoner>();
		Avatar = PS && PS->Avatar.bSet ? PS->Avatar : FRYAvatarTables::Preset(*FString::Printf(TEXT("Prisoner_%d"), FMath::Max(0, LookIndex) + 1));
		ApplyLook();
		GM->RestorePrisoner(this); // F6-01: a player coming back gets their money and bags
	}
}

void ACH_Prisoner::UnPossessed()
{
	// F6-01: the body is leaving its player (logout, respawn): the player keeps what this stash holds
	if (HasAuthority())
	{
		if (APS_Prisoner* PS = GetPlayerState<APS_Prisoner>())
		{
			AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
			const float Solitary = GM ? GM->SettleBeforeLeaving(this) : 0.f; // G-175: what comes later is not in the record any more
			PS->CaptureFromStash(StashComponent);
			PS->SetSolitaryLeft(Solitary);
		}
	}
	Super::UnPossessed();
}

void ACH_Prisoner::OnRep_PrisonerNumber()
{
	RefreshChestCard();
}

void ACH_Prisoner::OnRep_LookIndex()
{
	ApplyLook();
}

void ACH_Prisoner::OnRep_Avatar()
{
	ApplyLook();
}

void ACH_Prisoner::SetAvatar(const FRYAvatar& Look)
{
	if (HasAuthority() && Look.bSet && Look != Avatar)
	{
		Avatar = Look;
		ApplyLook();
	}
}

void ACH_Prisoner::OnAvatarDressed()
{
	WearHeadlampOf(*AvatarComponent);
	RefreshChestCard();
}

void ACH_Prisoner::WearHeadlampOf(const UCOMP_Avatar& Worn)
{
	FVector Shift = FVector::ZeroVector;
	float Scale = 1.f;
	Worn.GetHeadlamp(Shift, Scale);
	PlaceHeadlamp(Shift, Scale);
}

void ACH_Prisoner::PlaceHeadlamp(const FVector& Shift, float Scale)
{
	const USkeletalMesh* Asset = GetMesh() ? GetMesh()->GetSkeletalMeshAsset() : nullptr;
	if (!HeadlampMesh || !Asset)
	{
		return;
	}
	// the lamp sits on the head bone; the shift says how far this head differs, in the body's rest pose
	const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
	FTransform HeadInMesh = FTransform::Identity;
	for (int32 Bone = Ref.FindBoneIndex(TEXT("Head")); Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
	{
		HeadInMesh = HeadInMesh * Ref.GetRefBonePose()[Bone];
	}
	const ACH_Prisoner* Defaults = GetClass()->GetDefaultObject<ACH_Prisoner>();
	HeadlampMesh->SetRelativeLocation(Defaults->HeadlampMesh->GetRelativeLocation() + HeadInMesh.InverseTransformVector(Shift));
	HeadlampMesh->SetWorldScale3D(FVector(Scale > 0.f ? Scale : 1.f)); // absolute scale, see the constructor
}

const FRYCharacterLookRow* ACH_Prisoner::GetLook() const
{
	return FRYCharacterLookRow::Find(LooksTable, TEXT("Prisoner"), LookIndex);
}

UMaterialInterface* ACH_Prisoner::GetArmMaterial() const
{
	const FRYCharacterLookRow* Look = Avatar.bSet ? nullptr : GetLook(); // G-161: a look of his own has arms of its own
	return Look ? Look->ArmMaterial.Get() : nullptr;
}

void ACH_Prisoner::ApplyLook()
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	const FRYCharacterLookRow* Look = GetLook();
	if (FirstPersonArmMesh && Look && Look->ArmMaterial)
	{
		FirstPersonArmMesh->SetMaterial(0, Look->ArmMaterial);
	}
	if (CharMesh && Avatar.bSet)
	{
		// G-161: the shared body and what he wears. Card and headlamp follow when the clothes are there (OnAvatarDressed)
		const USkeletalMesh* Before = CharMesh->GetSkeletalMeshAsset();
		if (!AvatarComponent->OnDressed.IsBoundToObject(this))
		{
			AvatarComponent->SetLeader(CharMesh);
			AvatarComponent->OnDressed.AddUObject(this, &ACH_Prisoner::OnAvatarDressed);
		}
		AvatarComponent->SetOwnHands(IsLocallyControlled() ? FirstPersonHands.Get() : nullptr); // the others never see their hands
		if (AvatarComponent->Wear(Avatar))
		{
			if (CharMesh->GetSkeletalMeshAsset() != Before)
			{
				ToolsComponent->RefreshEquippedToolVisuals(); // G-55: the grip belongs to the body's own hand
			}
			RefreshChestCard();
			return;
		}
	}
	if (CharMesh && Look && Look->Mesh)
	{
		if (CharMesh->GetSkeletalMeshAsset() != Look->Mesh)
		{
			CharMesh->EmptyOverrideMaterials();
			CharMesh->SetSkeletalMesh(Look->Mesh); // the same skeleton: the anim graph starts again on the new body
			ToolsComponent->RefreshEquippedToolVisuals(); // G-55: the grip belongs to the body's own hand
		}
		if (Look->Material)
		{
			CharMesh->SetMaterial(0, Look->Material);
		}
		if (FirstPersonHands && Look->FirstPersonArms)
		{
			FirstPersonHands->SetHandMesh(Look->FirstPersonArms); // G-63
		}
		PlaceHeadlamp(Look->HeadlampShift, Look->HeadlampScale);
	}
	RefreshChestCard();
}

void ACH_Prisoner::RefreshChestCard()
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (!ChestCardText || !CharMesh)
	{
		return;
	}
	ChestCardText->SetText(PrisonerNumber > 0 ? FText::FromString(FString::FromInt(PrisonerNumber)) : FText::GetEmpty());

	// The card in the mesh's rest pose (measured on the texture), turned into an offset from the chest bone so
	// the number rides along with every animation.
	const USkeletalMesh* Asset = CharMesh->GetSkeletalMeshAsset();
	if (!Asset)
	{
		return;
	}
	const FReferenceSkeleton& RefSkeleton = Asset->GetRefSkeleton();
	int32 BoneIndex = RefSkeleton.FindBoneIndex(ChestCardBone);
	if (BoneIndex == INDEX_NONE)
	{
		return;
	}
	FTransform BoneInMesh = FTransform::Identity;
	for (; BoneIndex != INDEX_NONE; BoneIndex = RefSkeleton.GetParentIndex(BoneIndex))
	{
		BoneInMesh = BoneInMesh * RefSkeleton.GetRefBonePose()[BoneIndex];
	}
	const FRYCharacterLookRow* Look = GetLook();
	const FRYCharacterLookRow Card = Look ? *Look : FRYCharacterLookRow(); // G-50: the defaults are the V3 prisoner's card
	const FVector CardNormal = Card.CardNormal.GetSafeNormal();
	const FVector CardUp = Card.CardUp.GetSafeNormal();
	FTransform CardInMesh(FRotationMatrix::MakeFromXZ(CardNormal, CardUp).ToQuat(),
		Card.CardAt + CardNormal * 0.25f);
	if (Avatar.bSet && Asset == UCOMP_Avatar::BodyMesh())
	{
		// G-161: the card of the top he wears, moved along with his belly; a vest has none
		const bool bCard = AvatarComponent->GetCard(CardInMesh) && AvatarComponent->IsDressed();
		CardInMesh.AddToTranslation(CardInMesh.GetUnitAxis(EAxis::X) * 0.25);
		if (!bCard)
		{
			ChestCardText->SetText(FText::GetEmpty());
		}
	}
	ChestCardText->SetRelativeTransform(CardInMesh.GetRelativeTransform(BoneInMesh));
}

void ACH_Prisoner::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();
	VoiceComponent->SetupProximityVoice();
}

void ACH_Prisoner::PawnClientRestart()
{
	Super::PawnClientRestart();
	ApplyLook(); // G-161: only now is it certain that these are his own hands
}

void ACH_Prisoner::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ACH_Prisoner, bIsTased);
	DOREPLIFETIME(ACH_Prisoner, bGettingUp);
	DOREPLIFETIME(ACH_Prisoner, bFlung);
	DOREPLIFETIME(ACH_Prisoner, bHandsUp);
	DOREPLIFETIME(ACH_Prisoner, SeatState);
	DOREPLIFETIME(ACH_Prisoner, AdminGameMode);
	DOREPLIFETIME(ACH_Prisoner, AdminCheatFlags);
	DOREPLIFETIME(ACH_Prisoner, PrisonerNumber);
	DOREPLIFETIME(ACH_Prisoner, LookIndex);
	DOREPLIFETIME(ACH_Prisoner, Avatar);
}

void ACH_Prisoner::PreReplication(IRepChangedPropertyTracker& ChangedPropertyTracker)
{
	Super::PreReplication(ChangedPropertyTracker);
	if (bStoodNow)
	{
		// Whoever got him up has put him on his feet by now, each seat in its own way
		bStoodNow = false;
		SeatState.StoodAt = GetActorLocation();
		SeatState.StoodPush = GetCharacterMovement() ? GetCharacterMovement()->PendingLaunchVelocity : FVector::ZeroVector;
	}
}

void ACH_Prisoner::WakeUpInDorm()
{
	const AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (!GM)
	{
		return;
	}
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->StopMovementImmediately();
	}
	TeleportTo(GM->GetDormWakeLocation(), FRotator::ZeroRotator, false, true);
	StashComponent->CurrentOxygen = StashComponent->MaxOxygen;
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Koğuşta kendine geldin.")));
	}
}

bool ACH_Prisoner::IsAdminCheatFromMode(EAdminCheat Cheat) const
{
	switch (Cheat)
	{
	case EAdminCheat::InfiniteStamina:
	case EAdminCheat::TaserImmunity:
	case EAdminCheat::InfiniteOxygen:
		return AdminGameMode != EAdminGameMode::Normal;
	case EAdminCheat::Unseen:
		return AdminGameMode == EAdminGameMode::Spectator;
	default:
		return false;
	}
}

void ACH_Prisoner::AdminSetGameMode(EAdminGameMode NewMode)
{
	if (!HasAuthority() || NewMode == AdminGameMode)
	{
		return;
	}
	// G-21: flying / spectating starts off the seat
	if (NewMode != EAdminGameMode::Normal && IsSeated())
	{
		LeaveSeat();
	}

	const bool bWasSpectating = IsAdminSpectating();
	if (NewMode == EAdminGameMode::Spectator)
	{
		SpectatorReturnLocation = GetActorLocation();
	}

	AdminGameMode = NewMode;
	if (HasAdminCheat(EAdminCheat::TaserImmunity))
	{
		TaseStunTimer = 0.f;
	}
	SetActorHiddenInGame(IsAdminSpectating());
	ApplyAdminState();

	if (bWasSpectating)
	{
		PlaceAfterSpectating();
	}
}

void ACH_Prisoner::AdminSetCheat(EAdminCheat Cheat, bool bEnable)
{
	if (!HasAuthority())
	{
		return;
	}

	const uint8 Bit = 1 << static_cast<uint8>(Cheat);
	AdminCheatFlags = bEnable ? (AdminCheatFlags | Bit) : (AdminCheatFlags & ~Bit);
	if (Cheat == EAdminCheat::TaserImmunity && bEnable)
	{
		TaseStunTimer = 0.f; // Tick ends a stun that is already running
	}
	ApplyAdminState();
}

void ACH_Prisoner::AdminRefillVitals()
{
	if (!HasAuthority())
	{
		return;
	}

	if (StaminaComponent)
	{
		StaminaComponent->RefillFull();
	}
	TaseStunTimer = 0.f;
	if (StashComponent)
	{
		StashComponent->CurrentOxygen = StashComponent->MaxOxygen;
	}
}

void ACH_Prisoner::OnRep_AdminState()
{
	ApplyAdminState();
}

void ACH_Prisoner::ApplyAdminState()
{
	SetActorEnableCollision(!IsAdminSpectating());

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->bCheatFlying = IsAdminFlying();
		const bool bIsFlyingNow = MoveComp->MovementMode == MOVE_Flying;
		if (!bIsTased && bIsFlyingNow != IsAdminFlying())
		{
			RestoreMovementMode();
		}
	}
	const bool bCanSprintNow = StaminaComponent ? (StaminaComponent->WantsToSprint() && !StaminaComponent->IsExhausted()) : false;
	SetMoveSpeed(bCanSprintNow && !bIsTased);
}

void ACH_Prisoner::RestoreMovementMode()
{
	if (IsSeated())
	{
		return; // G-110: stunned in a seat that he keeps: he walks again when he gets up (ApplySeatState)
	}
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->SetMovementMode(IsAdminFlying() ? MOVE_Flying : MOVE_Walking);
	}
}

void ACH_Prisoner::SetMoveSpeed(bool bSprinting)
{
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		if (bIsTased)
		{
			// G-316: letting go of Shift, tiring or an admin switch must not give the legs back during a stun
			MoveComp->MaxWalkSpeed = 0.f;
			MoveComp->MaxFlySpeed = 0.f;
			return;
		}
		const float Multiplier = (HasAdminCheat(EAdminCheat::DoubleSpeed) ? 2.f : 1.f) * (StaminaComponent && StaminaComponent->IsBoosted() ? StaminaComponent->BoostSpeedScale : 1.f);
		MoveComp->MaxWalkSpeed = (bSprinting ? SprintSpeed : WalkSpeed) * Multiplier;
		MoveComp->MaxFlySpeed = (bSprinting ? 2400.f : 1000.f) * Multiplier;
	}
}

void ACH_Prisoner::PlaceAfterSpectating()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Stay here only if there is ground below and the capsule can be nudged out of any wall
	FVector Spot = GetActorLocation();
	FHitResult Ground;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);
	const bool bHasGround = World->LineTraceSingleByChannel(Ground, Spot, Spot - FVector(0.f, 0.f, 50000.f), ECC_Pawn, Params);
	if (!bHasGround || !World->FindTeleportSpot(this, Spot, GetActorRotation()))
	{
		Spot = SpectatorReturnLocation;
	}
	SetActorLocation(Spot, false, nullptr, ETeleportType::TeleportPhysics);
}

void ACH_Prisoner::FellOutOfWorld(const UDamageType& DamageType)
{
	if (IsAdminSpectating())
	{
		// Noclip can dive below KillZ, where the pawn would be destroyed for good
		if (HasAuthority())
		{
			SetActorLocation(SpectatorReturnLocation, false, nullptr, ETeleportType::TeleportPhysics);
		}
		return;
	}
	// A prisoner destroyed here could never come back, so they wake up in the dorm instead
	if (HasAuthority())
	{
		if (GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			WakeUpInDorm();
		}
		else
		{
			Super::FellOutOfWorld(DamageType);
		}
	}
}

void ACH_Prisoner::ApplyTaserStun(float DurationSeconds)
{
	if (!HasAuthority() || HasAdminCheat(EAdminCheat::TaserImmunity))
	{
		return;
	}

	StartKnockdown(DurationSeconds);

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("ELEKTROŞOK YEDİN! (%.1f sn yerde kaldın!)"), TaseStunTimer)), ENotifySeverity::Danger);
	}
}

void ACH_Prisoner::StartKnockdown(float DurationSeconds)
{
	bIsTased = true;
	bGettingUp = false;
	bHandsUp = false;
	bFlung = false; // UCOMP_SeaJunk::Fling says so afterwards
	TaseStunTimer = FMath::Max(TaseFallSeconds + GetUpSeconds + 0.5f, DurationSeconds);

	ToolsComponent->DestroyActiveBobber();
	UnCrouch();
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		// F2-10: Keep gravity active so mid-air tased players fall to the ground instead of freezing in MOVE_None.
		MoveComp->Velocity.X = 0.f;
		MoveComp->Velocity.Y = 0.f;
		MoveComp->Velocity.Z = FMath::Min(0.f, MoveComp->Velocity.Z);
		MoveComp->MaxWalkSpeed = 0.f;
		MoveComp->MaxFlySpeed = 0.f;
	}
}

void ACH_Prisoner::FinishKnockdown()
{
	bIsTased = false;
	bGettingUp = false;
	RestoreMovementMode();
	SetMoveSpeed(StaminaComponent && StaminaComponent->WantsToSprint() && !StaminaComponent->IsExhausted()); // G-316: Shift held through the stun

	const bool bArrested = bArrestPending;
	bArrestPending = false;
	const bool bWasFlung = bFlung;
	bFlung = false;

	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (bArrested && GM)
	{
		GM->SendToSolitary(this);
	}
	else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(bWasFlung ? TEXT("Ayağa kalktın.") : TEXT("Ayağa kalktın! Gardiyandan uzaklaş!")));
	}
}

void ACH_Prisoner::SitInSeat(USceneComponent* Seat, ERYSeatPose Pose)
{
	if (!HasAuthority() || !Seat)
	{
		return;
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (*It != this && It->GetSeat() == Seat)
		{
			return; // G-99: a seat holds one, whatever its owner thinks
		}
	}
	SeatState.Seat = Seat;
	SeatState.Pose = Pose == ERYSeatPose::None ? ERYSeatPose::Rocket : Pose;
	bStoodNow = false;
	ApplySeatState();
	ForceNetUpdate();
}

void ACH_Prisoner::LeaveSeat()
{
	if (!HasAuthority() || (!SeatState.Seat && !bSeatApplied))
	{
		return;
	}
	SeatState.Seat = nullptr;
	SeatState.Pose = ERYSeatPose::None;
	++SeatState.Stood;
	bStoodNow = true;
	ApplySeatState();
	ForceNetUpdate();
}

bool ACH_Prisoner::TeleportTo(const FVector& DestLocation, const FRotator& DestRotation, bool bIsATest, bool bNoCheck)
{
	if (!bIsATest && HasAuthority() && (IsSeated() || bSeatApplied))
	{
		LeaveSeat();
	}
	return Super::TeleportTo(DestLocation, DestRotation, bIsATest, bNoCheck);
}

void ACH_Prisoner::OnRep_SeatState()
{
	ApplySeatState();
	const bool bGotUp = !SeatState.Seat && bSatHere && SeatState.Stood != SeenStood;
	SeenStood = SeatState.Stood;
	if (!SeatState.Seat)
	{
		bSatHere = false;
	}
	if (bGotUp && GetLocalRole() == ROLE_AutonomousProxy)
	{
		// G-110: to the same place and with the same push as on the server, so the first step from there is the same on both
		SetActorLocation(SeatState.StoodAt, false, nullptr, ETeleportType::TeleportPhysics);
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			if (!FVector(SeatState.StoodPush).IsNearlyZero())
			{
				Move->Launch(SeatState.StoodPush);
			}
		}
	}
}

void ACH_Prisoner::SetSeatLook(const FRotator& FromSeat)
{
	if (HasAuthority() && IsSeated())
	{
		SeatLook = FRotator(FMath::ClampAngle(FromSeat.Pitch, -89.f, 89.f), FRotator::NormalizeAxis(FromSeat.Yaw), 0.f);
		bSeatLook = true;
	}
}

void ACH_Prisoner::TickSeatLook()
{
	AController* C = GetController();
	if (!C || !SeatState.Seat)
	{
		return;
	}
	const float SeatYaw = static_cast<float>(SeatState.Seat->GetComponentRotation().Yaw);
	if (HasAuthority())
	{
		if (bSeatLook && !IsLocallyControlled())
		{
			C->SetControlRotation(FRotator(SeatLook.Pitch, SeatYaw + SeatLook.Yaw, 0.f)); // the seat may be driving
		}
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (GetLocalRole() != ROLE_AutonomousProxy || Now < NextSeatLook)
	{
		return;
	}
	const FRotator View = C->GetControlRotation();
	const FRotator Look(FRotator::NormalizeAxis(View.Pitch), FRotator::NormalizeAxis(View.Yaw - SeatYaw), 0.f);
	if (!bSeatLook || !Look.Equals(SeatLook, 1.f) || Now >= SeatLookAgain) // again now and then: one may get lost
	{
		bSeatLook = true;
		SeatLook = Look;
		NextSeatLook = Now + 0.1;
		SeatLookAgain = Now + 1.5;
		InteractionComponent->Server_SeatLook(FRotator::CompressAxisToShort(Look.Pitch), FRotator::CompressAxisToShort(Look.Yaw));
	}
}

void ACH_Prisoner::ApplySeatState()
{
	// G-21: set up / torn down from SeatState alone (not from the current attachment): the replicated attachment may
	// arrive before or after this state, and a seat whose actor is destroyed first detaches the body on its own
	UCharacterMovementComponent* Move = GetCharacterMovement();
	UCapsuleComponent* Capsule = GetCapsuleComponent();
	USceneComponent* Seat = IsValid(SeatState.Seat) ? SeatState.Seat.Get() : nullptr;
	if (Seat)
	{
		const bool bFirst = !bSeatApplied;
		bSeatApplied = true;
		bSatHere = true;
		if (bFirst)
		{
			bSeatLook = false;
		}
		if (bFirst && GetMesh())
		{
			bSeatSavedAutonomousTickPose = GetMesh()->bOnlyAllowAutonomousTickPose;
			GetMesh()->bOnlyAllowAutonomousTickPose = false;
		}
		if (Move)
		{
			// a crouched body stands up for the seat now (the movement tick that would do it is about to stop)
			if (bIsCrouched && (HasAuthority() || IsLocallyControlled()))
			{
				Move->bWantsToCrouch = false;
				Move->UnCrouch(false);
			}
			Move->bWantsToCrouch = false;
			Move->StopMovementImmediately();
			Move->DisableMovement();
			// No moves to the server and no corrections back while riding the seat (with lag a late correction
			// would put the body back at the seat's origin)
			Move->SetComponentTickEnabled(false);
		}
		if (Capsule)
		{
			Capsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (GetRootComponent()->GetAttachParent() != Seat)
		{
			AttachToComponent(Seat, FAttachmentTransformRules(EAttachmentRule::SnapToTarget, EAttachmentRule::SnapToTarget, EAttachmentRule::KeepWorld, false));
		}
		SetActorRelativeLocation(FVector(0.f, 0.f, Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 90.f));
		SetActorRelativeRotation(FRotator::ZeroRotator);
		if (URYPrisonerMovementComponent* Walk = Cast<URYPrisonerMovementComponent>(Move))
		{
			// G-99: with its tick off the walk would never finish the glide: the others would see him sit askew for good
			Walk->EndGlide();
			if (bFirst)
			{
				Walk->ForgetMoves(); // G-110
			}
		}
		if (bFirst)
		{
			if (AController* C = GetController())
			{
				FRotator View = Seat->GetComponentRotation();
				if (const ADormFixture* Fixture = Cast<ADormFixture>(Seat->GetOwner()))
				{
					// G-249: he sees himself lie or sit there, from in front of the furniture (the same turn on every machine: they know his look)
					View.Pitch += Fixture->GetSeatViewPitch();
					View.Yaw += Fixture->GetSeatViewYaw();
					if (IsLocallyControlled() && !bIsThirdPerson)
					{
						bSeatTurnedView = true;
						ToggleCameraPerspective();
					}
				}
				else if (const ASeatedGameTable* GameTable = Cast<ASeatedGameTable>(Seat->GetOwner()))
				{
					View.Pitch += GameTable->GetSeatViewPitch(); // G-08, G-109: down to the table
				}
				else if (const AGymStation* Gym = Cast<AGymStation>(Seat->GetOwner()))
				{
					View.Pitch += Gym->GetSeatViewPitch(); // G-124
				}
				else if (ASlotMachine::SatOn(this))
				{
					View.Pitch += ASlotMachine::GetSeatViewPitch(); // G-365: the reels before him
				}
				else if (ARollingLog::RiddenBy(this))
				{
					View.Pitch = -36.f; // G-361: the log under his feet and the way ahead
				}
				View.Roll = 0.f; // G-90: nothing ever takes it out again: a seat that stands askew would tilt the view for good
				C->SetControlRotation(View);
			}
		}
	}
	else if (bSeatApplied)
	{
		bSeatApplied = false;
		if (GetMesh())
		{
			GetMesh()->bOnlyAllowAutonomousTickPose = bSeatSavedAutonomousTickPose;
		}
		if (GetRootComponent()->GetAttachParent())
		{
			DetachFromActor(FDetachmentTransformRules(EDetachmentRule::KeepWorld, EDetachmentRule::KeepWorld, EDetachmentRule::KeepWorld, false));
		}
		SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
		if (bSeatTurnedView)
		{
			bSeatTurnedView = false;
			if (bIsThirdPerson)
			{
				ToggleCameraPerspective(); // G-249: back into his own eyes
			}
		}
		if (AController* C = GetController(); C && C->GetControlRotation().Roll != 0.f)
		{
			const FRotator View = C->GetControlRotation();
			C->SetControlRotation(FRotator(View.Pitch, View.Yaw, 0.f)); // G-90
		}
		if (Capsule)
		{
			Capsule->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		}
		if (Move)
		{
			Move->SetComponentTickEnabled(true);
			Move->SetMovementMode(MOVE_Falling);
			if (URYPrisonerMovementComponent* Walk = Cast<URYPrisonerMovementComponent>(Move))
			{
				Walk->ResumeMoves(); // G-110
			}
		}
	}
}

void ACH_Prisoner::OnRep_IsTased()
{
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		if (bIsTased)
		{
			if (!bFlung) // G-165: he flies on
			{
				MoveComp->Velocity.X = 0.f;
				MoveComp->Velocity.Y = 0.f;
				MoveComp->Velocity.Z = FMath::Min(0.f, MoveComp->Velocity.Z);
			}
			MoveComp->MaxWalkSpeed = 0.f;
			MoveComp->MaxFlySpeed = 0.f;
		}
		else
		{
			RestoreMovementMode();
			SetMoveSpeed(StaminaComponent && StaminaComponent->WantsToSprint() && !StaminaComponent->IsExhausted());
		}
	}
}

void ACH_Prisoner::ToggleCameraPerspective()
{
	bIsThirdPerson = !bIsThirdPerson;
	ApplyCameraPerspective();
	ToolsComponent->RefreshEquippedToolVisuals();
}

void ACH_Prisoner::ApplyCameraPerspective()
{
	if (FirstPersonCamera)
	{
		FirstPersonCamera->SetActive(!bIsThirdPerson);
	}
	if (ThirdPersonCamera)
	{
		ThirdPersonCamera->SetActive(bIsThirdPerson);
	}
	if (USkeletalMeshComponent* CharMesh = GetMesh())
	{
		// In 3rd person show own body; in 1st person hide own head/body from own camera
		CharMesh->SetOwnerNoSee(!bIsThirdPerson);
	}
	if (ChestCardText)
	{
		ChestCardText->SetOwnerNoSee(!bIsThirdPerson);
	}
	if (HeadlampMesh)
	{
		HeadlampMesh->SetOwnerNoSee(!bIsThirdPerson);
	}
	AvatarComponent->SyncWithLeader(); // G-161: his clothes too
	if (JunkComponent)
	{
		JunkComponent->RefreshView(); // G-165
	}
}
