#include "Player/CH_Prisoner.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "Player/ItemPickupActor.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Core/InteractableInterface.h"
#include "EngineUtils.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Misc/ConfigCacheIni.h"
#include "AudioDevice.h"
#include "Net/VoiceConfig.h"
#include "Sound/SoundAttenuation.h"
#include "UI/PC_PrisonerController_K2.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/MineOreNode.h"
#include "WorkStations/VoxelMineGrid.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Animation/AnimSequence.h"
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
	struct FHeldToolSetup
	{
		FVector Grip;        // Point on the handle that sits in the fist, in tool space
		float BodyScale;     // Tool scale in the body's hand
		float ViewScale;     // Tool scale in the owner's first-person view
		FVector ViewGrip;    // Where the fist sits in camera space
		FVector ViewElbow;   // The first-person forearm leaves the fist toward this point (camera space)
	};

	const FHeldToolSetup HeldToolSetups[4] = {
		{ FVector(0.f, 0.f, 20.f),    0.65f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // PickAxe
		{ FVector(-15.2f, 0.f, 36.f), 0.75f, 0.36f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // Hoe
		{ FVector(-6.2f, -3.f, 20.f), 0.70f, 0.34f, FVector(43.f, 21.f, -17.f), FVector(4.f, 34.f, -40.f) }, // FishingRod
		{ FVector(0.f, 0.f, 6.5f),    0.68f, 0.44f, FVector(40.f, 19.f, -15.f), FVector(40.f, 40.f, 6.f) },  // Flashlight
	};

	// Grip frame under the palm relative to the RightHand bone (+Z toward the thumb, +X along the knuckles).
	// The imported skeleton carries a x100 bone scale, hence the tiny offset and the 0.01 scale.
	const FName RightHandBone(TEXT("RightHand"));
	// The chest bone the white inmate card sits on
	const FName ChestCardBone(TEXT("Spine1"));
	const FTransform HandGrip(FQuat(0.40571f, -0.35477f, -0.56961f, 0.62055f).GetNormalized(),
		FVector(-0.041553f, -0.105708f, -0.080088f), FVector(0.01f));

	constexpr float FlashlightLumens = 3000.f;
	constexpr float FlashlightRadius = 1800.f;

	// The knocked-down body, see TasedAnims
	enum EKnockdownPose : uint8 { PoseStanding, PoseFalling, PoseLying, PoseGettingUp };
	constexpr float FallSeconds = 0.8f;
	constexpr float GetUpSeconds = 1.2f;

	FVector ViewToolLocation(int32 ToolIdx, const FRotator& ToolRot)
	{
		const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
		return Setup.ViewGrip - ToolRot.RotateVector(Setup.Grip * Setup.ViewScale);
	}
}

ACH_Prisoner::ACH_Prisoner()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = WalkSpeed;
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

	CarryAttachPoint = CreateDefaultSubobject<USceneComponent>(TEXT("CarryAttachPoint"));
	CarryAttachPoint->SetupAttachment(FirstPersonCamera);
	CarryAttachPoint->SetRelativeLocation(FVector(90.f, 0.f, -20.f));

	EquippedToolMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EquippedToolMesh"));
	EquippedToolMesh->SetupAttachment(FirstPersonCamera);
	EquippedToolMesh->SetRelativeLocation(BaseToolRelLoc);
	EquippedToolMesh->SetRelativeRotation(BaseToolRelRot);
	EquippedToolMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EquippedToolMesh->SetCastShadow(false);

	ToolReelMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ToolReelMesh"));
	ToolReelMesh->SetupAttachment(EquippedToolMesh);
	ToolReelMesh->SetRelativeLocation(FVector(-15.5f, 0.1f, 44.3f));
	ToolReelMesh->SetRelativeRotation(FRotator::ZeroRotator);
	ToolReelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ToolReelMesh->SetCastShadow(false);
	ToolReelMesh->SetVisibility(false);

	FirstPersonArmMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FirstPersonArmMesh"));
	FirstPersonArmMesh->SetupAttachment(FirstPersonCamera);
	FirstPersonArmMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FirstPersonArmMesh->SetCastShadow(false);
	FirstPersonArmMesh->SetOnlyOwnerSee(true);
	FirstPersonArmMesh->SetVisibility(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm.SM_Prisoner_V3_FPArm"));
	if (FPArmFinder.Succeeded()) { FirstPersonArm_Shaft = FPArmFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> FPArmFlashFinder(TEXT("/Game/Art/Characters/Rigged/SM_Prisoner_V3_FPArm_Flash.SM_Prisoner_V3_FPArm_Flash"));
	if (FPArmFlashFinder.Succeeded()) { FirstPersonArm_Flashlight = FPArmFlashFinder.Object; }

	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* Att = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("EquippedUpgAttach_Lv%d"), i + 2));
		Att->SetupAttachment(EquippedToolMesh);
		Att->SetRelativeLocation(FVector::ZeroVector);
		Att->SetRelativeRotation(FRotator::ZeroRotator);
		Att->SetRelativeScale3D(FVector(1.f));
		Att->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Att->SetCastShadow(false);
		Att->SetVisibility(false);
		EquippedUpgradeAttachments.Add(Att);
	}

	FlashlightBeam = CreateDefaultSubobject<USpotLightComponent>(TEXT("FlashlightBeam"));
	FlashlightBeam->SetupAttachment(FirstPersonCamera);
	FlashlightBeam->SetRelativeLocation(FVector(54.f, 16.f, -13.f)); // just past the held flashlight's lens
	FlashlightBeam->SetIntensityUnits(ELightUnits::Lumens);
	FlashlightBeam->SetIntensity(FlashlightLumens);
	FlashlightBeam->SetAttenuationRadius(FlashlightRadius);
	FlashlightBeam->SetInnerConeAngle(18.f);
	FlashlightBeam->SetOuterConeAngle(36.f);
	FlashlightBeam->SetLightColor(FLinearColor(1.0f, 0.92f, 0.74f));
	FlashlightBeam->SetVisibility(false);

	ProximityVOIPTalker = CreateDefaultSubobject<UVOIPTalker>(TEXT("ProximityVOIPTalker"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PickAxeFinder(TEXT("/Game/Art/Tools/SM_Tool_PickAxe.SM_Tool_PickAxe"));
	if (PickAxeFinder.Succeeded()) { ToolMesh_PickAxe = PickAxeFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> HoeFinder(TEXT("/Game/Art/Tools/SM_Tool_Hoe.SM_Tool_Hoe"));
	if (HoeFinder.Succeeded()) { ToolMesh_Hoe = HoeFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> RodFinder(TEXT("/Game/Art/Tools/SM_Tool_FishingRod.SM_Tool_FishingRod"));
	if (RodFinder.Succeeded()) { ToolMesh_FishingRod = RodFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> ReelFinder(TEXT("/Game/Art/Tools/SM_FishingRod_Reel.SM_FishingRod_Reel"));
	if (ReelFinder.Succeeded()) { ToolMesh_FishingReel = ReelFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FlashFinder(TEXT("/Game/Art/Tools/SM_Tool_Flashlight.SM_Tool_Flashlight"));
	if (FlashFinder.Succeeded()) { ToolMesh_Flashlight = FlashFinder.Object; }

	if (USkeletalMeshComponent* CharMesh = GetMesh())
	{
		CharMesh->SetRelativeLocation(FVector(0.f, 0.f, -88.f));
		CharMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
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

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle.Anim_Prisoner_V3_Idle"));
	if (IdleFinder.Succeeded()) { IdleAnim = IdleFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk.Anim_Prisoner_V3_Walk"));
	if (WalkFinder.Succeeded()) { WalkAnim = WalkFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Run.Anim_Prisoner_V3_Run"));
	if (RunFinder.Succeeded()) { RunAnim = RunFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> JumpFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Jump.Anim_Prisoner_V3_Jump"));
	if (JumpFinder.Succeeded()) { JumpAnim = JumpFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> CarryFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Carry.Anim_Prisoner_V3_Carry"));
	if (CarryFinder.Succeeded()) { CarryAnim = CarryFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> ShoveFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Shove.Anim_Prisoner_V3_Shove"));
	if (ShoveFinder.Succeeded()) { ShoveAnim = ShoveFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> SwingFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_ToolSwing.Anim_Prisoner_V3_ToolSwing"));
	ToolSwingAnim = SwingFinder.Object;

	static ConstructorHelpers::FObjectFinder<UAnimSequence> HandsUpFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_HandsUp.Anim_Prisoner_V3_HandsUp"));
	HandsUpAnim = HandsUpFinder.Object;

	static ConstructorHelpers::FObjectFinder<UAnimSequence> TasedFallFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Tased_Fall.Anim_Prisoner_V3_Tased_Fall"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> TasedLoopFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Tased_Loop.Anim_Prisoner_V3_Tased_Loop"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> TasedGetUpFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Tased_GetUp.Anim_Prisoner_V3_Tased_GetUp"));
	TasedAnims = { TasedFallFinder.Object, TasedLoopFinder.Object, TasedGetUpFinder.Object };

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleHoldFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle_Hold.Anim_Prisoner_V3_Idle_Hold"));
	ToolHoldAnims.Add(IdleHoldFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkHoldFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk_Hold.Anim_Prisoner_V3_Walk_Hold"));
	ToolHoldAnims.Add(WalkHoldFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunHoldFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Run_Hold.Anim_Prisoner_V3_Run_Hold"));
	ToolHoldAnims.Add(RunHoldFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> JumpHoldFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Jump_Hold.Anim_Prisoner_V3_Jump_Hold"));
	ToolHoldAnims.Add(JumpHoldFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFlashFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle_Flash.Anim_Prisoner_V3_Idle_Flash"));
	FlashlightHoldAnims.Add(IdleFlashFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFlashFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk_Flash.Anim_Prisoner_V3_Walk_Flash"));
	FlashlightHoldAnims.Add(WalkFlashFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFlashFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Run_Flash.Anim_Prisoner_V3_Run_Flash"));
	FlashlightHoldAnims.Add(RunFlashFinder.Object);

	static ConstructorHelpers::FObjectFinder<UAnimSequence> JumpFlashFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Jump_Flash.Anim_Prisoner_V3_Jump_Flash"));
	FlashlightHoldAnims.Add(JumpFlashFinder.Object);
}

void ACH_Prisoner::BeginPlay()
{
	Super::BeginPlay();

	EnsureFallbackInputSetup();
	ApplyDefaultInputMappingContext();
	ApplyCameraPerspective();
	RefreshEquippedToolVisuals();
	RefreshChestCard();

	// Load saved client MouseSensitivity, MasterVolume & OpenMic from GameUserSettings.ini
	if (GConfig)
	{
		float SavedSens = 1.0f;
		if (GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MouseSensitivity"), SavedSens, GGameUserSettingsIni))
		{
			MouseSensitivity = FMath::Clamp(SavedSens, 0.2f, 2.5f);
		}
		float SavedVol = 1.0f;
		if (GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), SavedVol, GGameUserSettingsIni))
		{
			if (UWorld* World = GetWorld())
			{
				if (FAudioDeviceHandle AudioDev = World->GetAudioDevice())
				{
					AudioDev->SetTransientPrimaryVolume(FMath::Clamp(SavedVol, 0.f, 1.f));
				}
			}
		}
		bool SavedOpenMic = false;
		if (GConfig->GetBool(TEXT("/Script/RocketYard.Settings"), TEXT("OpenMic"), SavedOpenMic, GGameUserSettingsIni))
		{
			bOpenMicEnabled = SavedOpenMic;
		}
	}

	SetupProximityVoice();
	if (bOpenMicEnabled)
	{
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			PC->StartTalking();
		}
	}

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

	if (HasAuthority())
	{
		if (ToolLevels.Num() < 4)
		{
			ToolLevels = { 1, 1, 1, 1 };
		}
		ApplyToolLevelEffects();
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
		GrantDevItem(TEXT("Tallow"), TEXT("Ic Yagi"), 100);
		StashComponent->PersonalBlackMarketCoins = FMath::Max(StashComponent->PersonalBlackMarketCoins, 500);
	}
#endif
}

void ACH_Prisoner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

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
		bGettingUp = TaseStunTimer <= GetUpSeconds && !bArrestPending && !bFaintPending;
		if (TaseStunTimer <= 0.f)
		{
			FinishKnockdown();
		}
	}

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
			FirstPersonCamera->SetRelativeLocation(FVector(0.f, Jitter * 0.5f, CamZ));
			// Control rotation overrides the component's own, so the tilt only shows while that is off
			FirstPersonCamera->bUsePawnControlRotation = TaseCameraAlpha < 0.01f;
			FRotator LyingView = GetControlRotation();
			LyingView.Roll = 52.f * TaseCameraAlpha + Jitter;
			FirstPersonCamera->SetWorldRotation(LyingView);
		}
	}

	UpdateLocomotionAnimation(DeltaSeconds);
	// The replicated attachment is the server's view; on every machine the catch belongs where this viewer expects it
	if (HeldFloppingFish && HeldFloppingFish->GetRootComponent() && HeldFloppingFish->GetRootComponent()->GetAttachParent() != GetCatchParent())
	{
		AttachCatchMeshToView(HeldFloppingFish);
	}
	// Possession can arrive after BeginPlay, so switch between hand and camera as soon as it changes
	if (bToolOnBody != ShouldShowToolOnBody())
	{
		RefreshEquippedToolVisuals();
	}
	UpdateToolSwing(DeltaSeconds);
	UpdateFirstPersonArm();

	if (HasAuthority())
	{
		TimeSinceLastDamage += DeltaSeconds;
		if (TimeSinceLastDamage >= 4.0f && CurrentHealth < MaxHealth && !bIsTased)
		{
			CurrentHealth = FMath::Min(MaxHealth, CurrentHealth + 3.5f * DeltaSeconds);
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
	if (IsAdminFlying() || bIsTased)
	{
		return; // Space climbs while flying; no jumping while tased
	}
	if (StaminaComponent && !StaminaComponent->CanJump())
	{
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
	return Super::CanJumpInternal_Implementation();
}

void ACH_Prisoner::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	if (StaminaComponent && (HasAuthority() || IsLocallyControlled()))
	{
		StaminaComponent->TryConsumeJump();
	}
}

void ACH_Prisoner::PlayOneShot(UAnimSequence* Anim, float Seconds)
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (CharMesh && Anim && KnockdownPose == PoseStanding)
	{
		ActiveLocomotionAnim = Anim;
		ShoveAnimTimer = Seconds;
		CharMesh->PlayAnimation(Anim, false);
	}
}

bool ACH_Prisoner::UpdateKnockdownAnimation(float DeltaSeconds)
{
	if (!bIsTased)
	{
		KnockdownPose = PoseStanding;
		return false;
	}

	KnockdownPoseTimer -= DeltaSeconds;
	uint8 NewPose = KnockdownPose;
	if (bGettingUp)
	{
		NewPose = PoseGettingUp;
	}
	else if (KnockdownPose == PoseStanding || KnockdownPose == PoseGettingUp)
	{
		NewPose = PoseFalling;
		KnockdownPoseTimer = FallSeconds;
	}
	else if (KnockdownPose == PoseFalling && KnockdownPoseTimer <= 0.f)
	{
		NewPose = PoseLying;
	}

	if (NewPose != KnockdownPose)
	{
		KnockdownPose = NewPose;
		ShoveAnimTimer = 0.f;
		ActiveLocomotionAnim = TasedAnims[NewPose - PoseFalling];
		GetMesh()->PlayAnimation(ActiveLocomotionAnim, NewPose == PoseLying);
	}
	return true;
}

void ACH_Prisoner::UpdateLocomotionAnimation(float DeltaSeconds)
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (!CharMesh || !CharMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	if (UpdateKnockdownAnimation(DeltaSeconds))
	{
		return;
	}

	// Let a one-shot (shove, tool blow) finish cleanly before resuming locomotion
	if (ShoveAnimTimer > 0.f)
	{
		ShoveAnimTimer = FMath::Max(0.f, ShoveAnimTimer - DeltaSeconds);
		return;
	}

	const bool bIsFalling = GetCharacterMovement() && GetCharacterMovement()->IsFalling();
	const float Speed2D = GetVelocity().Size2D();
	UAnimSequence* DesiredAnim = IdleAnim;
	bool bShouldLoop = true;
	int32 HoldIndex = 0;

	if (bHandsUp && HandsUpAnim && Speed2D < 15.f)
	{
		DesiredAnim = HandsUpAnim;
		HoldIndex = INDEX_NONE;
	}
	else if (bIsFalling && JumpAnim)
	{
		DesiredAnim = JumpAnim;
		bShouldLoop = false;
		HoldIndex = 3;
	}
	else if (CarriedActor != nullptr && CarryAnim)
	{
		DesiredAnim = CarryAnim;
		HoldIndex = INDEX_NONE;
	}
	else if (Speed2D >= 460.f && RunAnim)
	{
		DesiredAnim = RunAnim;
		HoldIndex = 2;
	}
	else if (Speed2D >= 15.f && WalkAnim)
	{
		DesiredAnim = WalkAnim;
		HoldIndex = 1;
	}

	// Same clip with the right hand closed around the equipped tool
	if (EquippedToolSlot > 0 && HeldFloppingFish == nullptr)
	{
		const TArray<TObjectPtr<UAnimSequence>>& HoldSet = (EquippedToolSlot == 4) ? FlashlightHoldAnims : ToolHoldAnims;
		if (HoldSet.IsValidIndex(HoldIndex) && HoldSet[HoldIndex])
		{
			DesiredAnim = HoldSet[HoldIndex];
		}
	}

	if (DesiredAnim && DesiredAnim != ActiveLocomotionAnim)
	{
		ActiveLocomotionAnim = DesiredAnim;
		CharMesh->PlayAnimation(DesiredAnim, bShouldLoop);
	}
}

void ACH_Prisoner::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	EnsureFallbackInputSetup();
	ApplyDefaultInputMappingContext();

	if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		if (MoveAction)
		{
			EnhancedInput->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ACH_Prisoner::HandleMove);
		}
		if (LookAction)
		{
			EnhancedInput->BindAction(LookAction, ETriggerEvent::Triggered, this, &ACH_Prisoner::HandleLook);
		}
		if (JumpAction)
		{
			EnhancedInput->BindAction(JumpAction, ETriggerEvent::Started, this, &ACharacter::Jump);
			EnhancedInput->BindAction(JumpAction, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
		}
		if (InteractAction)
		{
			EnhancedInput->BindAction(InteractAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleInteract);
		}
		if (ShoveAction)
		{
			EnhancedInput->BindAction(ShoveAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleShove);
		}
		if (ToolSlot1Action)
		{
			EnhancedInput->BindAction(ToolSlot1Action, ETriggerEvent::Started, this, &ACH_Prisoner::HandleEquipSlot1);
		}
		if (ToolSlot2Action)
		{
			EnhancedInput->BindAction(ToolSlot2Action, ETriggerEvent::Started, this, &ACH_Prisoner::HandleEquipSlot2);
		}
		if (ToolSlot3Action)
		{
			EnhancedInput->BindAction(ToolSlot3Action, ETriggerEvent::Started, this, &ACH_Prisoner::HandleEquipSlot3);
		}
		if (ToolSlot4Action)
		{
			EnhancedInput->BindAction(ToolSlot4Action, ETriggerEvent::Started, this, &ACH_Prisoner::HandleEquipSlot4);
		}
		if (ToolHolsterAction)
		{
			EnhancedInput->BindAction(ToolHolsterAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleHolster);
		}
		if (FlashlightToggleAction)
		{
			EnhancedInput->BindAction(FlashlightToggleAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleToggleFlashlight);
		}
		if (PrimaryUseAction)
		{
			EnhancedInput->BindAction(PrimaryUseAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandlePrimaryUse);
			EnhancedInput->BindAction(PrimaryUseAction, ETriggerEvent::Completed, this, &ACH_Prisoner::HandlePrimaryUseRelease);
		}
		if (FlipToolAction)
		{
			EnhancedInput->BindAction(FlipToolAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleFlipTool);
		}
		if (CameraToggleAction)
		{
			EnhancedInput->BindAction(CameraToggleAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleToggleCamera);
		}
		if (SprintAction)
		{
			EnhancedInput->BindAction(SprintAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleSprintStart);
			EnhancedInput->BindAction(SprintAction, ETriggerEvent::Completed, this, &ACH_Prisoner::HandleSprintStop);
		}
		if (InventoryToggleAction)
		{
			EnhancedInput->BindAction(InventoryToggleAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleToggleInventory);
		}
	}

	// Bind ESC and P (PIE-safe fallback) for Pause & Settings Menu + [V] for Proximity Voice Push-to-Talk
	if (PlayerInputComponent)
	{
		PlayerInputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &ACH_Prisoner::HandleTogglePauseMenu);
		PlayerInputComponent->BindKey(EKeys::P, IE_Pressed, this, &ACH_Prisoner::HandleTogglePauseMenu);
		PlayerInputComponent->BindKey(EKeys::V, IE_Pressed, this, &ACH_Prisoner::HandleVoicePTTStart);
		PlayerInputComponent->BindKey(EKeys::V, IE_Released, this, &ACH_Prisoner::HandleVoicePTTStop);
	}
}

void ACH_Prisoner::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	SetupProximityVoice();

	if (AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr)
	{
		PrisonerNumber = GM->GetPrisonerNumber(GetPlayerState());
		RefreshChestCard();
	}
}

void ACH_Prisoner::OnRep_PrisonerNumber()
{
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
	const FVector CardNormal = FVector(0.317f, 0.872f, 0.372f).GetSafeNormal();
	const FVector CardUp = FVector(-0.03f, -0.432f, 0.901f).GetSafeNormal();
	const FTransform CardInMesh(FRotationMatrix::MakeFromXZ(CardNormal, CardUp).ToQuat(),
		FVector(16.0f, 8.53f, 93.46f) + CardNormal * 0.25f);
	ChestCardText->SetRelativeTransform(CardInMesh.GetRelativeTransform(BoneInMesh));
}

void ACH_Prisoner::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();
	SetupProximityVoice();
}

void ACH_Prisoner::SetupProximityVoice()
{
	if (!ProximityVOIPTalker)
	{
		return;
	}

	if (!ProximityVoiceAttenuation)
	{
		ProximityVoiceAttenuation = NewObject<USoundAttenuation>(this, TEXT("ProximityVoiceAttenuation"));
		if (ProximityVoiceAttenuation)
		{
			ProximityVoiceAttenuation->Attenuation.bAttenuate = true;
			ProximityVoiceAttenuation->Attenuation.bSpatialize = true;
			ProximityVoiceAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
			ProximityVoiceAttenuation->Attenuation.AttenuationShapeExtents = FVector(320.f, 0.f, 0.f);
			ProximityVoiceAttenuation->Attenuation.FalloffDistance = 1650.f;
			ProximityVoiceAttenuation->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::Logarithmic;
		}
	}

	ProximityVOIPTalker->Settings.ComponentToAttachTo = GetRootComponent();
	ProximityVOIPTalker->Settings.AttenuationSettings = ProximityVoiceAttenuation;

	if (APlayerState* PS = GetPlayerState())
	{
		ProximityVOIPTalker->RegisterWithPlayerState(PS);
	}
}

void ACH_Prisoner::SetOpenMicEnabled(bool bEnableOpenMic)
{
	bOpenMicEnabled = bEnableOpenMic;
	if (GConfig)
	{
		GConfig->SetBool(TEXT("/Script/RocketYard.Settings"), TEXT("OpenMic"), bOpenMicEnabled, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (bOpenMicEnabled)
		{
			PC->StartTalking();
		}
		else if (!bVoicePTTActive)
		{
			PC->StopTalking();
		}
	}
}

void ACH_Prisoner::HandleVoicePTTStart()
{
	bVoicePTTActive = true;
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->StartTalking();
	}
}

void ACH_Prisoner::HandleVoicePTTStop()
{
	bVoicePTTActive = false;
	if (!bOpenMicEnabled)
	{
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			PC->StopTalking();
		}
	}
}

void ACH_Prisoner::EnsureFallbackInputSetup()
{
	if (!MoveAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Axis2D;
		MoveAction = Action;
	}
	if (!LookAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Axis2D;
		LookAction = Action;
	}
	if (!JumpAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Boolean;
		JumpAction = Action;
	}
	if (!InteractAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Boolean;
		InteractAction = Action;
	}
	if (!ShoveAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Boolean;
		ShoveAction = Action;
	}
	auto EnsureBoolAction = [this](TObjectPtr<UInputAction>& Slot)
	{
		if (!Slot)
		{
			UInputAction* Action = NewObject<UInputAction>(this);
			Action->ValueType = EInputActionValueType::Boolean;
			Slot = Action;
		}
	};
	EnsureBoolAction(ToolSlot1Action);
	EnsureBoolAction(ToolSlot2Action);
	EnsureBoolAction(ToolSlot3Action);
	EnsureBoolAction(ToolSlot4Action);
	EnsureBoolAction(ToolHolsterAction);
	EnsureBoolAction(FlashlightToggleAction);
	EnsureBoolAction(PrimaryUseAction);
	EnsureBoolAction(FlipToolAction);
	EnsureBoolAction(CameraToggleAction);
	EnsureBoolAction(SprintAction);
	EnsureBoolAction(InventoryToggleAction);

	if (!DefaultMappingContext)
	{
		UInputMappingContext* Context = NewObject<UInputMappingContext>(this);

		auto AddSwizzle = [Context](FEnhancedActionKeyMapping& Mapping)
		{
			UInputModifierSwizzleAxis* Swizzle = NewObject<UInputModifierSwizzleAxis>(Context);
			Swizzle->Order = EInputAxisSwizzle::YXZ;
			Mapping.Modifiers.Add(Swizzle);
		};
		auto AddNegate = [Context](FEnhancedActionKeyMapping& Mapping, bool bX = true, bool bY = true, bool bZ = true)
		{
			UInputModifierNegate* Negate = NewObject<UInputModifierNegate>(Context);
			Negate->bX = bX;
			Negate->bY = bY;
			Negate->bZ = bZ;
			Mapping.Modifiers.Add(Negate);
		};

		FEnhancedActionKeyMapping& WMap = Context->MapKey(MoveAction, EKeys::W);
		AddSwizzle(WMap);

		FEnhancedActionKeyMapping& SMap = Context->MapKey(MoveAction, EKeys::S);
		AddSwizzle(SMap);
		AddNegate(SMap);

		Context->MapKey(MoveAction, EKeys::D);

		FEnhancedActionKeyMapping& AMap = Context->MapKey(MoveAction, EKeys::A);
		AddNegate(AMap);

		FEnhancedActionKeyMapping& LookMap = Context->MapKey(LookAction, EKeys::Mouse2D);
		AddNegate(LookMap, false, true, false);

		Context->MapKey(JumpAction, EKeys::SpaceBar);
		Context->MapKey(InteractAction, EKeys::E);
		Context->MapKey(ShoveAction, EKeys::F);
		Context->MapKey(ToolSlot1Action, EKeys::One);
		Context->MapKey(ToolSlot2Action, EKeys::Two);
		Context->MapKey(ToolSlot3Action, EKeys::Three);
		Context->MapKey(ToolSlot4Action, EKeys::Four);
		Context->MapKey(ToolHolsterAction, EKeys::Zero);
		Context->MapKey(FlashlightToggleAction, EKeys::T);
		Context->MapKey(PrimaryUseAction, EKeys::LeftMouseButton);
		Context->MapKey(FlipToolAction, EKeys::R);
		Context->MapKey(CameraToggleAction, EKeys::C); // V is push-to-talk
		Context->MapKey(SprintAction, EKeys::LeftShift);
		Context->MapKey(InventoryToggleAction, EKeys::Tab);

		DefaultMappingContext = Context;
	}
}

void ACH_Prisoner::ApplyDefaultInputMappingContext()
{
	if (!IsLocallyControlled() || !DefaultMappingContext)
	{
		return;
	}

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			if (!Subsystem->HasMappingContext(DefaultMappingContext))
			{
				Subsystem->AddMappingContext(DefaultMappingContext, 0);
			}
		}

		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

void ACH_Prisoner::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ACH_Prisoner, CarriedActor);
	DOREPLIFETIME(ACH_Prisoner, EquippedToolSlot);
	DOREPLIFETIME(ACH_Prisoner, bFlashlightOn);
	DOREPLIFETIME(ACH_Prisoner, bPickAxeInAxeMode);
	DOREPLIFETIME(ACH_Prisoner, ActiveFishingBobber);
	DOREPLIFETIME(ACH_Prisoner, HeldFloppingFish);
	DOREPLIFETIME(ACH_Prisoner, bIsTased);
	DOREPLIFETIME(ACH_Prisoner, bGettingUp);
	DOREPLIFETIME(ACH_Prisoner, bHandsUp);
	DOREPLIFETIME(ACH_Prisoner, CurrentHealth);
	DOREPLIFETIME(ACH_Prisoner, ToolLevels);
	DOREPLIFETIME(ACH_Prisoner, AdminGameMode);
	DOREPLIFETIME(ACH_Prisoner, AdminCheatFlags);
	DOREPLIFETIME(ACH_Prisoner, PrisonerNumber);
}

int32 ACH_Prisoner::GetToolLevel(int32 ToolIndex) const
{
	if (ToolLevels.IsValidIndex(ToolIndex))
	{
		return FMath::Clamp(ToolLevels[ToolIndex], 1, MaxToolLevel);
	}
	return 1;
}

void ACH_Prisoner::GetUpgradeCostForNextLevel(int32 CurrentLevel, int32& OutWood, int32& OutMetal, int32& OutCash)
{
	switch (CurrentLevel)
	{
	case 1:  OutWood = 10; OutMetal = 4;  OutCash = 50;  break;
	case 2:  OutWood = 20; OutMetal = 8;  OutCash = 120; break;
	case 3:  OutWood = 30; OutMetal = 14; OutCash = 250; break;
	case 4:  OutWood = 45; OutMetal = 22; OutCash = 450; break;
	default: OutWood = 0;  OutMetal = 0;  OutCash = 0;   break;
	}
}

bool ACH_Prisoner::CanAffordToolUpgrade(int32 ToolIndex, int32& OutHaveWood, int32& OutHaveMetal, int32& OutHaveCash) const
{
	OutHaveWood = 0;
	OutHaveMetal = 0;
	OutHaveCash = 0;
	const int32 CurLv = GetToolLevel(ToolIndex);
	if (CurLv >= MaxToolLevel || !StashComponent)
	{
		return false;
	}
	for (const FInventoryItemData& It : StashComponent->LegalBasket)
	{
		if (It.ItemId == FName(TEXT("Wood")))         { OutHaveWood  += FMath::Max(1, It.Quantity); }
		if (It.ItemId == FName(TEXT("MetalSupport"))) { OutHaveMetal += FMath::Max(1, It.Quantity); }
	}
	OutHaveCash = StashComponent->PersonalBlackMarketCoins;

	int32 ReqWood = 0, ReqMetal = 0, ReqCash = 0;
	GetUpgradeCostForNextLevel(CurLv, ReqWood, ReqMetal, ReqCash);
	return (OutHaveWood >= ReqWood && OutHaveMetal >= ReqMetal && OutHaveCash >= ReqCash);
}

UStaticMesh* ACH_Prisoner::GetToolPreviewMesh(int32 ToolIndex, UStaticMesh*& OutOptionalReelMesh) const
{
	OutOptionalReelMesh = nullptr;
	switch (ToolIndex)
	{
	case 0: return ToolMesh_PickAxe.Get();
	case 1: return ToolMesh_Hoe.Get();
	case 2:
		OutOptionalReelMesh = ToolMesh_FishingReel.Get();
		return ToolMesh_FishingRod.Get();
	case 3: return ToolMesh_Flashlight.Get();
	default: return ToolMesh_PickAxe.Get();
	}
}

void ACH_Prisoner::Server_UpgradeTool_Implementation(int32 ToolIndex)
{
	if (!HasAuthority() || ToolIndex < 0 || ToolIndex >= 4 || !StashComponent)
	{
		return;
	}
	if (ToolLevels.Num() < 4)
	{
		ToolLevels = { 1, 1, 1, 1 };
	}
	const int32 CurLv = GetToolLevel(ToolIndex);
	if (CurLv >= MaxToolLevel)
	{
		return;
	}

	int32 HaveWood = 0, HaveMetal = 0, HaveCash = 0;
	if (!CanAffordToolUpgrade(ToolIndex, HaveWood, HaveMetal, HaveCash))
	{
		return;
	}

	int32 ReqWood = 0, ReqMetal = 0, ReqCash = 0;
	GetUpgradeCostForNextLevel(CurLv, ReqWood, ReqMetal, ReqCash);

	auto ConsumeLegal = [this](const FName ItemId, int32 Needed)
	{
		for (int32 i = StashComponent->LegalBasket.Num() - 1; i >= 0 && Needed > 0; --i)
		{
			if (StashComponent->LegalBasket[i].ItemId == ItemId)
			{
				const int32 Take = FMath::Min(StashComponent->LegalBasket[i].Quantity, Needed);
				StashComponent->LegalBasket[i].Quantity -= Take;
				Needed -= Take;
				if (StashComponent->LegalBasket[i].Quantity <= 0)
				{
					StashComponent->LegalBasket.RemoveAt(i);
				}
			}
		}
	};

	ConsumeLegal(FName(TEXT("Wood")), ReqWood);
	ConsumeLegal(FName(TEXT("MetalSupport")), ReqMetal);
	StashComponent->PersonalBlackMarketCoins = FMath::Max(0, StashComponent->PersonalBlackMarketCoins - ReqCash);

	ToolLevels[ToolIndex] = FMath::Clamp(CurLv + 1, 1, MaxToolLevel);
	ApplyToolLevelEffects();
}

void ACH_Prisoner::OnRep_ToolLevels()
{
	ApplyToolLevelEffects();
}

void ACH_Prisoner::ApplyToolLevelEffects()
{
	if (FlashlightBeam)
	{
		const float Mult = GetFlashlightRangeMultiplier();
		FlashlightBeam->SetIntensity(FlashlightLumens * Mult);
		FlashlightBeam->SetAttenuationRadius(FlashlightRadius * Mult);
		FlashlightBeam->SetOuterConeAngle(FMath::Clamp(36.f + (GetToolLevel(3) - 1) * 5.f, 36.f, 58.f));
	}
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::ApplyHealthDamage(float Amount)
{
	if (!HasAuthority() || Amount <= 0.f || HasAdminCheat(EAdminCheat::GodMode))
	{
		return;
	}
	TimeSinceLastDamage = 0.f;
	CurrentHealth = FMath::Clamp(CurrentHealth - Amount, 0.f, MaxHealth);
	if (CurrentHealth <= 0.f)
	{
		Faint();
	}
}

void ACH_Prisoner::Heal(float Amount)
{
	if (HasAuthority() && Amount > 0.f)
	{
		CurrentHealth = FMath::Min(MaxHealth, CurrentHealth + Amount);
	}
}

void ACH_Prisoner::Faint()
{
	if (!HasAuthority() || bFaintPending)
	{
		return;
	}

	StashComponent->DropPersonalCash(0.25f, GetActorLocation() + GetActorForwardVector() * 60.f);
	bFaintPending = true;
	StartKnockdown(3.f);
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("BAYILDIN! Paranin bir kismi yere sacildi...")), ENotifySeverity::Danger);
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
	CurrentHealth = MaxHealth * 0.5f;
	StashComponent->CurrentOxygen = StashComponent->MaxOxygen;
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kogusta kendine geldin. Biraz yemek ye, canini topla.")));
	}
}

bool ACH_Prisoner::IsAdminCheatFromMode(EAdminCheat Cheat) const
{
	switch (Cheat)
	{
	case EAdminCheat::GodMode:
	case EAdminCheat::InfiniteStamina:
	case EAdminCheat::TaserImmunity:
	case EAdminCheat::InfiniteOxygen:
		return AdminGameMode != EAdminGameMode::Normal;
	case EAdminCheat::NoSuspicion:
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

	CurrentHealth = MaxHealth;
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
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->SetMovementMode(IsAdminFlying() ? MOVE_Flying : MOVE_Walking);
	}
}

void ACH_Prisoner::SetMoveSpeed(bool bSprinting)
{
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		const float Multiplier = HasAdminCheat(EAdminCheat::DoubleSpeed) ? 2.f : 1.f;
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
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("ELEKTROSOK YEDIN! (%.1f sn yerde kaldin!)"), TaseStunTimer)), ENotifySeverity::Danger);
	}
}

void ACH_Prisoner::StartKnockdown(float DurationSeconds)
{
	bIsTased = true;
	bGettingUp = false;
	bHandsUp = false;
	TaseStunTimer = FMath::Max(FallSeconds + GetUpSeconds + 0.5f, DurationSeconds);

	if (ActiveFishingBobber)
	{
		ActiveFishingBobber->Destroy();
		ActiveFishingBobber = nullptr;
	}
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
	SetMoveSpeed(false);

	const bool bFainted = bFaintPending;
	const bool bArrested = bArrestPending;
	bFaintPending = false;
	bArrestPending = false;

	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (bFainted)
	{
		WakeUpInDorm();
	}
	else if (bArrested && GM)
	{
		GM->SendToSolitary(this);
	}
	else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ayaga kalktin! Gardiyandan uzaklas!")));
	}
}

void ACH_Prisoner::OnRep_IsTased()
{
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		if (bIsTased)
		{
			MoveComp->Velocity.X = 0.f;
			MoveComp->Velocity.Y = 0.f;
			MoveComp->Velocity.Z = FMath::Min(0.f, MoveComp->Velocity.Z);
			MoveComp->MaxWalkSpeed = 0.f;
			MoveComp->MaxFlySpeed = 0.f;
		}
		else
		{
			RestoreMovementMode();
			SetMoveSpeed(false);
		}
	}
}

void ACH_Prisoner::HandleMove(const FInputActionValue& Value)
{
	if (bIsTased)
	{
		return;
	}
	const FVector2D MovementVector = Value.Get<FVector2D>();
	if (Controller)
	{
		AddMovementInput(IsAdminFlying() ? GetControlRotation().Vector() : GetActorForwardVector(), MovementVector.Y);
		AddMovementInput(GetActorRightVector(), MovementVector.X);
	}
}

void ACH_Prisoner::HandleLook(const FInputActionValue& Value)
{
	const FVector2D LookAxisVector = Value.Get<FVector2D>();
	if (Controller)
	{
		AddControllerYawInput(LookAxisVector.X * MouseSensitivity);
		AddControllerPitchInput(LookAxisVector.Y * MouseSensitivity);
	}
}

void ACH_Prisoner::SetMouseSensitivity(float NewSensitivity)
{
	MouseSensitivity = FMath::Clamp(NewSensitivity, 0.2f, 2.5f);
	if (GConfig)
	{
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MouseSensitivity"), MouseSensitivity, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}

void ACH_Prisoner::HandleInteract()
{
	if (IsAdminSpectating() || bIsTased)
	{
		return;
	}
	if (HeldFloppingFish != nullptr)
	{
		Server_SlapHeldFish();
		return;
	}
	Server_TryInteract();
}

void ACH_Prisoner::HandleShove()
{
	if (IsAdminSpectating() || bIsTased)
	{
		return;
	}
	Server_MeleeShove();
}

void ACH_Prisoner::Multicast_PlayShoveAnim_Implementation()
{
	PlayOneShot(ShoveAnim, 0.60f);
}

void ACH_Prisoner::Multicast_PlayToolSwing_Implementation()
{
	PlayOneShot(ToolSwingAnim, 0.50f);
}

void ACH_Prisoner::HandleEquipSlot1() { Server_EquipToolSlot(EquippedToolSlot == 1 ? 0 : 1); }
void ACH_Prisoner::HandleEquipSlot2() { Server_EquipToolSlot(EquippedToolSlot == 2 ? 0 : 2); }
void ACH_Prisoner::HandleEquipSlot3() { Server_EquipToolSlot(EquippedToolSlot == 3 ? 0 : 3); }
void ACH_Prisoner::HandleEquipSlot4() { Server_EquipToolSlot(EquippedToolSlot == 4 ? 0 : 4); }
void ACH_Prisoner::HandleHolster()    { Server_EquipToolSlot(0); }
void ACH_Prisoner::HandleToggleFlashlight() { Server_ToggleFlashlight(); }

void ACH_Prisoner::HandlePrimaryUse()
{
	if (bIsTased || IsAdminSpectating())
	{
		return;
	}
	if (HeldFloppingFish != nullptr)
	{
		Server_SlapHeldFish();
		return;
	}
	if (EquippedToolSlot == 4)
	{
		Server_ToggleFlashlight();
	}
	else if (EquippedToolSlot == 3)
	{
		if (ActiveFishingBobber != nullptr)
		{
			if (ActiveFishingBobber->BobberState == EFishingBobberState::Reeling || ActiveFishingBobber->BobberState == EFishingBobberState::Biting)
			{
				Server_SetFishingReelHeld(true);
			}
			else
			{
				TriggerToolSwing();
				Server_ReelFishingLine();
			}
		}
		else
		{
			bChargingCast = true;
			CastChargeAlpha = 0.25f;
		}
	}
	else if (EquippedToolSlot > 0 && ToolSwingTimer <= 0.04f && ToolFlipTimer <= 0.02f)
	{
		if (EquippedToolSlot == 1 || EquippedToolSlot == 2)
		{
			if (StaminaComponent && !StaminaComponent->CanSwing())
			{
				return;
			}
			// Predictive deduction on remote owning client; listen-server host deducts in Server_SwingTool_Implementation.
			if (!HasAuthority() && StaminaComponent)
			{
				StaminaComponent->TryConsumeSwing();
			}
		}
		TriggerToolSwing();
		Server_SwingTool();
	}
}

void ACH_Prisoner::HandlePrimaryUseRelease()
{
	if (ActiveFishingBobber != nullptr)
	{
		Server_SetFishingReelHeld(false);
	}
	if (bChargingCast)
	{
		bChargingCast = false;
		const float Power = FMath::Clamp(CastChargeAlpha, 0.25f, 1.f);
		CastChargeAlpha = 0.f;
		if (EquippedToolSlot == 3 && ActiveFishingBobber == nullptr)
		{
			TriggerToolSwing();
			Server_CastFishingLine(Power);
		}
	}
}

void ACH_Prisoner::Server_CastFishingLine_Implementation(float ChargeAlpha)
{
	if (EquippedToolSlot != 3 || ActiveFishingBobber != nullptr || !GetWorld() || bIsTased)
	{
		return;
	}
	Multicast_PlayToolSwing();

	const FVector SpawnLoc = GetFishingRodTipWorldLocation();
	const FVector AimDir = GetControlRotation().Vector();
	const float Speed = FMath::Lerp(680.f, 1480.f, FMath::Clamp(ChargeAlpha, 0.f, 1.f));
	const FVector LaunchVel = AimDir * Speed + FVector(0.f, 0.f, 320.f);

	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (AFishingBobber* Bobber = GetWorld()->SpawnActor<AFishingBobber>(AFishingBobber::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params))
	{
		ActiveFishingBobber = Bobber;
		Bobber->LaunchFromCaster(this, LaunchVel);
	}
}

void ACH_Prisoner::Server_ReelFishingLine_Implementation()
{
	if (ActiveFishingBobber)
	{
		ActiveFishingBobber->HandleReelInput();
	}
}

void ACH_Prisoner::Server_SetFishingReelHeld_Implementation(bool bHeld)
{
	if (ActiveFishingBobber)
	{
		ActiveFishingBobber->SetReelHeld(bHeld);
	}
}

void ACH_Prisoner::Server_SlapHeldFish_Implementation()
{
	if (HeldFloppingFish)
	{
		HeldFloppingFish->ApplySlapFromHolder(this);
	}
}

void ACH_Prisoner::PickupFloppingFish(ACaughtSeaActor* Fish)
{
	if (!HasAuthority() || !Fish)
	{
		return;
	}
	HeldFloppingFish = Fish;
	AttachCatchMeshToView(Fish);
	RefreshEquippedToolVisuals();
}

USceneComponent* ACH_Prisoner::GetCatchParent() const
{
	return ShouldShowToolOnBody() ? static_cast<USceneComponent*>(GetMesh()) : FirstPersonCamera.Get();
}

void ACH_Prisoner::AttachCatchMeshToView(ACaughtSeaActor* Fish)
{
	if (!Fish || !FirstPersonCamera)
	{
		return;
	}
	if (ShouldShowToolOnBody())
	{
		Fish->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHandBone);
		Fish->SetActorRelativeLocation(HandGrip.GetLocation());
		return;
	}
	Fish->AttachToComponent(FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	Fish->SetActorRelativeLocation(FVector(46.f, 8.f, -14.f));
	Fish->SetActorRelativeRotation(FRotator(0.f, -85.f, 0.f));
}

void ACH_Prisoner::ClearHeldFloppingFish(ACaughtSeaActor* Fish)
{
	if (HeldFloppingFish == Fish)
	{
		HeldFloppingFish = nullptr;
		RefreshEquippedToolVisuals();
	}
}

void ACH_Prisoner::OnRep_HeldFloppingFish()
{
	if (HeldFloppingFish)
	{
		AttachCatchMeshToView(HeldFloppingFish);
	}
	RefreshEquippedToolVisuals();
}

FVector ACH_Prisoner::GetFishingRodTipWorldLocation() const
{
	if (EquippedToolMesh && EquippedToolMesh->IsVisible())
	{
		return EquippedToolMesh->GetComponentTransform().TransformPosition(FVector(0.f, 0.f, 155.f));
	}
	if (FirstPersonCamera)
	{
		return FirstPersonCamera->GetComponentLocation() + GetControlRotation().Vector() * 75.f + FVector(0.f, 0.f, 10.f);
	}
	return GetActorLocation() + GetActorForwardVector() * 75.f + FVector(0.f, 0.f, 60.f);
}

void ACH_Prisoner::ClearActiveBobber(AFishingBobber* Bobber)
{
	if (ActiveFishingBobber == Bobber)
	{
		ActiveFishingBobber = nullptr;
	}
}

void ACH_Prisoner::HandleFlipTool()
{
	if (EquippedToolSlot == 1 && ToolFlipTimer <= 0.02f)
	{
		Server_FlipPickAxeMode();
	}
}

void ACH_Prisoner::Server_FlipPickAxeMode_Implementation()
{
	if (EquippedToolSlot != 1)
	{
		return;
	}
	bPickAxeInAxeMode = !bPickAxeInAxeMode;
	OnRep_PickAxeMode();

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		const FString ModeMsg = bPickAxeInAxeMode
			? TEXT("Alet cevrildi: BALTA (Agac Kesme)")
			: TEXT("Alet cevrildi: KAZMA (Maden Kazma)");
		PC->Client_ShowStatusMessage(FText::FromString(ModeMsg));
	}
}

void ACH_Prisoner::OnRep_PickAxeMode()
{
	if (EquippedToolSlot == 1)
	{
		FlipStartYaw = bPickAxeInAxeMode ? 166.f : -14.f;
		FlipTargetYaw = bPickAxeInAxeMode ? -14.f : 166.f;
		BaseToolRelRot = bPickAxeInAxeMode
			? FRotator(14.f, -14.f, -8.f)
			: FRotator(-14.f, 166.f, 8.f);
		BaseToolRelLoc = ViewToolLocation(0, BaseToolRelRot);
		ToolFlipTimer = 0.22f;
		if (bToolOnBody)
		{
			RefreshEquippedToolVisuals();
		}
	}
}

void ACH_Prisoner::Server_SwingTool_Implementation()
{
	if ((EquippedToolSlot != 1 && EquippedToolSlot != 2) || !FirstPersonCamera || !GetWorld() || bIsTased)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if ((Now - LastServerSwingTime) < static_cast<double>(ServerSwingCooldown))
	{
		return;
	}
	if (StaminaComponent && !StaminaComponent->TryConsumeSwing())
	{
		return;
	}
	LastServerSwingTime = Now;

	Multicast_PlayToolSwing();

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector Dir = GetControlRotation().Vector();
	const FVector End = Start + (Dir * 400.f);

	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	// Check Pawn sweep first so hitting Guards works reliably (ACharacter capsules ignore ECC_Visibility by default!)
	FHitResult PawnHit;
	FCollisionObjectQueryParams PawnObjParams;
	PawnObjParams.AddObjectTypesToQuery(ECC_Pawn);
	if (GetWorld()->SweepSingleByObjectType(PawnHit, Start, End, FQuat::Identity, PawnObjParams, FCollisionShape::MakeSphere(32.f), Params))
	{
		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(PawnHit.GetActor()))
		{
			Guard->ProvokeByPrisoner(this);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")), ENotifySeverity::Danger);
			}
			return;
		}
	}

	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = Hit.GetActor();

		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitActor))
		{
			Guard->ProvokeByPrisoner(this);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")), ENotifySeverity::Danger);
			}
			return;
		}

		if (EquippedToolSlot == 1)
		{
			if (AVoxelMineGrid* MineGrid = Cast<AVoxelMineGrid>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					MineGrid->HandlePickaxeHit(this, Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi madeni kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveCarvableWall* CarveWall = Cast<ACaveCarvableWall>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					CarveWall->HandlePickaxeCarve(GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveDiggableGrid* DigGrid = Cast<ACaveDiggableGrid>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					DigGrid->HandlePickaxeHit(GetController(), Hit.ImpactPoint, Hit.ImpactNormal);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (ACaveEmbeddedFindActor* EmbeddedFind = Cast<ACaveEmbeddedFindActor>(HitActor))
			{
				EmbeddedFind->Interact_Implementation(GetController());
			}
			else if (AMineOreNode* OreNode = Cast<AMineOreNode>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					OreNode->ApplyPickaxeHit(this, Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi cevheri kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AMineShaftRockLayer* RockLayer = Cast<AMineShaftRockLayer>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					RockLayer->ApplyPickaxeHit(this, Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AMineElevator* Elevator = Cast<AMineElevator>(HitActor))
			{
				if (Dir.Z < -0.25f)
				{
					if (!bPickAxeInAxeMode)
					{
						Elevator->DigRockUnderCage(this, Hit.ImpactPoint);
					}
					else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
					{
						PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asansor tabanini kazmak icin [R] ile KAZMA tarafina cevir!")), ENotifySeverity::Warning);
					}
				}
			}
			else if (AChoppableTree* Tree = Cast<AChoppableTree>(HitActor))
			{
				if (bPickAxeInAxeMode)
				{
					Tree->ApplyAxeHit(this, Hit.ImpactPoint, Dir);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kazma tarafi agaci kesmez! [R] ile BALTA tarafina cevir!")), ENotifySeverity::Warning);
				}
			}
			else if (AFarmMole* Mole = Cast<AFarmMole>(HitActor))
			{
				Mole->ApplyHoeWhack(this);
			}
			else if (Cast<AFarmCropPlot>(HitActor))
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tarla icin [2] CAPA kullan!")), ENotifySeverity::Warning);
				}
			}
		}
		else if (EquippedToolSlot == 2)
		{
			if (AFarmMole* Mole = Cast<AFarmMole>(HitActor))
			{
				Mole->ApplyHoeWhack(this);
			}
			else if (AFarmCropPlot* Plot = Cast<AFarmCropPlot>(HitActor))
			{
				Plot->ApplyHoeHit(this, Hit.ImpactPoint);
			}
			else if (Cast<AChoppableTree>(HitActor))
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Agac kesmek icin [1] BALTA kullan!")), ENotifySeverity::Warning);
				}
			}
		}
	}
}

void ACH_Prisoner::Server_EquipToolSlot_Implementation(int32 NewSlot)
{
	if (bIsTased)
	{
		return;
	}
	EquippedToolSlot = FMath::Clamp(NewSlot, 0, 4);
	if (EquippedToolSlot != 3 && ActiveFishingBobber)
	{
		ActiveFishingBobber->Destroy();
		ActiveFishingBobber = nullptr;
	}
	if (EquippedToolSlot == 4)
	{
		bFlashlightOn = true;
	}
	else if (EquippedToolSlot == 0)
	{
		bFlashlightOn = false;
	}
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::Server_ToggleFlashlight_Implementation()
{
	bFlashlightOn = !bFlashlightOn;
	if (bFlashlightOn && EquippedToolSlot == 0)
	{
		EquippedToolSlot = 4;
	}
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::OnRep_EquippedTool()
{
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::OnRep_FlashlightOn()
{
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::HandleToggleCamera()
{
	ToggleCameraPerspective();
}

void ACH_Prisoner::HandleSprintStart()
{
	if (StaminaComponent)
	{
		StaminaComponent->SetWantsToSprint(true);
	}
	if (bIsTased || (StaminaComponent && !StaminaComponent->CanStartSprint()))
	{
		Server_SetSprinting(true);
		return;
	}
	SetMoveSpeed(true);
	Server_SetSprinting(true);
}

void ACH_Prisoner::HandleSprintStop()
{
	if (StaminaComponent)
	{
		StaminaComponent->SetWantsToSprint(false);
	}
	SetMoveSpeed(false);
	Server_SetSprinting(false);
}

void ACH_Prisoner::HandleToggleInventory()
{
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController()))
	{
		PC->ToggleInventoryUI();
	}
}

void ACH_Prisoner::HandleTogglePauseMenu()
{
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController()))
	{
		PC->TogglePauseMenuUI();
	}
}

void ACH_Prisoner::Server_SetSprinting_Implementation(bool bNewSprinting)
{
	if (StaminaComponent)
	{
		StaminaComponent->SetWantsToSprint(bNewSprinting);
	}
	const bool bAllowed = bNewSprinting && !bIsTased && (!StaminaComponent || StaminaComponent->CanStartSprint());
	SetMoveSpeed(bAllowed);
}

#if WITH_EDITOR
void ACH_Prisoner::Debug_SetSprintKey(bool bPressed)
{
	if (bPressed)
	{
		HandleSprintStart();
	}
	else
	{
		HandleSprintStop();
	}
}
#endif

void ACH_Prisoner::ToggleCameraPerspective()
{
	bIsThirdPerson = !bIsThirdPerson;
	ApplyCameraPerspective();
	RefreshEquippedToolVisuals();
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
}

bool ACH_Prisoner::ShouldShowToolOnBody() const
{
	return bIsThirdPerson || !IsLocallyControlled();
}

void ACH_Prisoner::UpdateFirstPersonArm()
{
	if (!FirstPersonArmMesh || !EquippedToolMesh)
	{
		return;
	}
	const int32 ToolIdx = EquippedToolSlot - 1;
	const bool bShowArm = !bToolOnBody && ToolIdx >= 0 && ToolIdx < 4 && EquippedToolMesh->IsVisible();
	FirstPersonArmMesh->SetVisibility(bShowArm);
	if (!bShowArm)
	{
		return;
	}

	FirstPersonArmMesh->SetStaticMesh(EquippedToolSlot == 4 ? FirstPersonArm_Flashlight : FirstPersonArm_Shaft);

	// Follow the tool's swing, flip and reel motion: fist on the handle, forearm toward the elbow
	const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
	const FTransform ToolRel = EquippedToolMesh->GetRelativeTransform();
	const FVector Grip = ToolRel.TransformPosition(Setup.Grip);
	const FVector Shaft = ToolRel.GetUnitAxis(EAxis::Z);
	// The fist follows the handle; when a swing turns the handle toward the elbow that frame degenerates and would
	// fold the sleeve into the camera, so then the forearm direction takes over
	const FVector ToGrip = (Grip - Setup.ViewElbow).GetSafeNormal();
	const FQuat FistOnHandle = FRotationMatrix::MakeFromZX(Shaft, ToGrip).ToQuat();
	const FQuat ForearmLed = FRotationMatrix::MakeFromXZ(ToGrip, Shaft).ToQuat();
	const float Degenerate = FMath::SmoothStep(0.55f, 0.9f, static_cast<float>(FMath::Abs(FVector::DotProduct(Shaft, ToGrip))));
	FirstPersonArmMesh->SetRelativeTransform(FTransform(
		FQuat::Slerp(FistOnHandle, ForearmLed, Degenerate), Grip, FVector(Setup.ViewScale / Setup.BodyScale)));
}

void ACH_Prisoner::RefreshEquippedToolVisuals()
{
	bToolOnBody = ShouldShowToolOnBody();
	if (EquippedToolMesh)
	{
		// Both hands are busy while holding a flopping fish, so hide the tool completely
		if (HeldFloppingFish != nullptr)
		{
			EquippedToolMesh->SetVisibility(false);
			if (ToolReelMesh)
			{
				ToolReelMesh->SetVisibility(false);
			}
			for (UStaticMeshComponent* Att : EquippedUpgradeAttachments)
			{
				if (Att) { Att->SetVisibility(false); }
			}
		}
		else if (FirstPersonCamera)
		{
			UStaticMesh* TargetMesh = nullptr;
			switch (EquippedToolSlot)
			{
			case 1:
				TargetMesh = ToolMesh_PickAxe;
				BaseToolRelRot = bPickAxeInAxeMode
					? FRotator(14.f, -14.f, -8.f)
					: FRotator(-14.f, 166.f, 8.f);
				break;
			case 2:
				TargetMesh = ToolMesh_Hoe;
				BaseToolRelRot = FRotator(16.f, -12.f, -6.f);
				break;
			case 3:
				TargetMesh = ToolMesh_FishingRod;
				BaseToolRelRot = FRotator(-20.f, 0.f, -4.f);
				break;
			case 4:
				TargetMesh = ToolMesh_Flashlight;
				BaseToolRelRot = FRotator(-82.f, -14.f, 0.f);
				break;
			default:
				TargetMesh = nullptr;
				break;
			}
			EquippedToolMesh->SetStaticMesh(TargetMesh);
			EquippedToolMesh->SetVisibility(TargetMesh != nullptr);

			const int32 ToolIdx = EquippedToolSlot - 1;
			if (TargetMesh)
			{
				const FHeldToolSetup& Setup = HeldToolSetups[ToolIdx];
				if (bToolOnBody)
				{
					EquippedToolMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHandBone);
					// The spike side faces forward in pick mode, the blade in axe mode
					const FQuat Facing(FVector::UpVector, (ToolIdx == 0 && !bPickAxeInAxeMode) ? PI : 0.f);
					const FTransform ToolInGrip(Facing, Facing.RotateVector(-Setup.Grip * Setup.BodyScale), FVector(Setup.BodyScale));
					EquippedToolMesh->SetRelativeTransform(ToolInGrip * HandGrip);
				}
				else
				{
					EquippedToolMesh->AttachToComponent(FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
					BaseToolRelLoc = ViewToolLocation(ToolIdx, BaseToolRelRot);
					EquippedToolMesh->SetRelativeTransform(FTransform(BaseToolRelRot, BaseToolRelLoc, FVector(Setup.ViewScale)));
				}
				EquippedToolMesh->SetCastShadow(bToolOnBody);
			}

			// Show cumulative LV.2..LV.5 3D upgrade attachments directly on the held tool!
			const int32 ToolLv = (ToolIdx >= 0 && ToolIdx < 4) ? GetToolLevel(ToolIdx) : 1;
			for (int32 i = 0; i < EquippedUpgradeAttachments.Num(); ++i)
			{
				if (UStaticMeshComponent* Att = EquippedUpgradeAttachments[i])
				{
					const int32 TierLv = i + 2;
					const bool bShowAtt = (TargetMesh != nullptr && ToolIdx >= 0 && ToolIdx < 4 && ToolLv >= TierLv);
					if (bShowAtt)
					{
						UStaticMesh* AttMesh = AItemUpgradePreviewStage::LoadUpgradeAttachmentMesh(ToolIdx, TierLv);
						Att->SetStaticMesh(AttMesh);
						Att->SetVisibility(AttMesh != nullptr);
					}
					else
					{
						Att->SetVisibility(false);
					}
				}
			}

			if (ToolReelMesh)
			{
				const bool bShowReel = (EquippedToolSlot == 3 && TargetMesh != nullptr && ToolMesh_FishingReel != nullptr);
				if (bShowReel)
				{
					ToolReelMesh->SetStaticMesh(ToolMesh_FishingReel);
					ToolReelMesh->SetRelativeLocation(FVector(-15.5f, 0.1f, 44.3f));
					ToolReelMesh->SetRelativeScale3D(FVector::OneVector);
					ToolReelMesh->SetRelativeRotation(FRotator(0.f, 0.f, ReelSpinAngle));
				}
				ToolReelMesh->SetVisibility(bShowReel);
			}
		}
	}
	if (FlashlightBeam)
	{
		FlashlightBeam->SetVisibility(bFlashlightOn);
	}
}

void ACH_Prisoner::TriggerToolSwing()
{
	ToolSwingTimer = 0.28f;
}

void ACH_Prisoner::UpdateToolSwing(float DeltaSeconds)
{
	if (!EquippedToolMesh)
	{
		return;
	}

	// 0) Spin the fishing rod reel & crank during cast charge, flight payout, and reeling
	if (ToolReelMesh && EquippedToolSlot == 3 && ToolReelMesh->IsVisible())
	{
		float SpinRateDegPerSec = 0.f;
		if (bChargingCast)
		{
			SpinRateDegPerSec = -160.f;
		}
		else if (ActiveFishingBobber)
		{
			switch (ActiveFishingBobber->BobberState)
			{
			case EFishingBobberState::Flying:
				SpinRateDegPerSec = -1140.f;
				break;
			case EFishingBobberState::Reeling:
				SpinRateDegPerSec = ActiveFishingBobber->bIsReelHeld
					? (280.f + ActiveFishingBobber->ReelSpeed * 980.f)
					: (ActiveFishingBobber->ReelSpeed * 420.f);
				break;
			default:
				break;
			}
		}

		if (!FMath::IsNearlyZero(SpinRateDegPerSec))
		{
			ReelSpinAngle = FMath::Fmod(ReelSpinAngle + SpinRateDegPerSec * DeltaSeconds, 360.f);
			ToolReelMesh->SetRelativeRotation(FRotator(0.f, 0.f, ReelSpinAngle));
		}
	}

	// On the body the tool is fixed in the hand; the motions below are for the first-person view only
	if (bToolOnBody)
	{
		ToolFlipTimer = FMath::Max(0.f, ToolFlipTimer - DeltaSeconds);
		ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds);
		if (bChargingCast && EquippedToolSlot == 3)
		{
			CastChargeAlpha = FMath::Min(1.f, CastChargeAlpha + DeltaSeconds * 0.95f);
		}
		return;
	}

	// 1) Smooth 180-deg flip animation between Axe blade & Pick spike ([R])
	if (ToolFlipTimer > 0.f)
	{
		ToolFlipTimer = FMath::Max(0.f, ToolFlipTimer - DeltaSeconds);
		const float Alpha = 1.f - (ToolFlipTimer / 0.22f);
		const float Smooth = FMath::SmoothStep(0.f, 1.f, Alpha);
		const float Toss = FMath::Sin(Alpha * PI);

		FRotator FlipRot = BaseToolRelRot;
		FlipRot.Yaw = FMath::Lerp(FlipStartYaw, FlipTargetYaw, Smooth);
		FlipRot.Roll += Toss * 14.f;
		FVector FlipLoc = BaseToolRelLoc + FVector(0.f, 0.f, Toss * 6.5f);
		EquippedToolMesh->SetRelativeLocation(FlipLoc);
		EquippedToolMesh->SetRelativeRotation(FlipRot);
		return;
	}

	// 1.5) Fishing rod charge wind-up while holding Left Click
	if (bChargingCast && EquippedToolSlot == 3)
	{
		CastChargeAlpha = FMath::Min(1.f, CastChargeAlpha + DeltaSeconds * 0.95f);
		FRotator ChargeRot = BaseToolRelRot;
		ChargeRot.Pitch += CastChargeAlpha * 32.f;
		FVector ChargeLoc = BaseToolRelLoc + FVector(-CastChargeAlpha * 8.f, 0.f, CastChargeAlpha * 6.f);
		EquippedToolMesh->SetRelativeLocation(ChargeLoc);
		EquippedToolMesh->SetRelativeRotation(ChargeRot);
		return;
	}

	// 2) Punchy Hurda-Pop swing curve: fast snap forward + bouncy settle
	if (ToolSwingTimer <= 0.f)
	{
		// Gentle rod pull wobble while reeling a hooked catch in first-person
		if (EquippedToolSlot == 3 && ActiveFishingBobber && ActiveFishingBobber->BobberState == EFishingBobberState::Reeling)
		{
			const float T = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			const float Tension = ActiveFishingBobber->ReelSpeed;
			const float TugFreq = 12.f + Tension * 10.f;
			FRotator ReelRot = BaseToolRelRot;
			ReelRot.Pitch += -4.f + Tension * 10.f + FMath::Sin(T * TugFreq) * (1.2f + Tension * 2.8f);
			ReelRot.Roll += FMath::Cos(T * (TugFreq * 0.7f)) * (1.0f + Tension * 2.0f);
			EquippedToolMesh->SetRelativeRotation(ReelRot);
			EquippedToolMesh->SetRelativeLocation(BaseToolRelLoc + FVector(-Tension * 3.5f, 0.f, Tension * 2.0f));
		}
		return;
	}
	ToolSwingTimer = FMath::Max(0.f, ToolSwingTimer - DeltaSeconds);
	const float Alpha = 1.f - (ToolSwingTimer / 0.28f);
	const float Swing = FMath::Sin(Alpha * PI);
	const float PitchDir = (EquippedToolSlot == 1 && !bPickAxeInAxeMode) ? 1.f : -1.f;
	FRotator SwingRot = BaseToolRelRot;
	SwingRot.Pitch += PitchDir * Swing * 58.f;
	SwingRot.Yaw   -= Swing * 18.f;
	FVector SwingLoc = BaseToolRelLoc + FVector(Swing * 14.f, -Swing * 6.f, -Swing * 8.f);
	EquippedToolMesh->SetRelativeLocation(SwingLoc);
	EquippedToolMesh->SetRelativeRotation(SwingRot);
}

void ACH_Prisoner::GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const
{
	OutStart = FirstPersonCamera ? FirstPersonCamera->GetComponentLocation() : GetPawnViewLocation();
	const FVector AimDir = Controller ? GetControlRotation().Vector() : GetBaseAimRotation().Vector();
	OutEnd = OutStart + (AimDir * InteractRange);
}

void ACH_Prisoner::Server_TryInteract_Implementation()
{
	if (!FirstPersonCamera || bIsTased)
	{
		return;
	}

	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	GetInteractionTrace(Start, End);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = HitResult.GetActor();
		if (HitActor && HitActor->Implements<UInteractableInterface>())
		{
			IInteractableInterface::Execute_Interact(HitActor, GetController());
		}
	}
}

void ACH_Prisoner::Server_MeleeShove_Implementation()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!FirstPersonCamera || bIsTased || Now < NextShoveTime)
	{
		return;
	}
	NextShoveTime = Now + 0.9;
	Multicast_PlayShoveAnim();

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * ShoveRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Pawn, Params))
	{
		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitResult.GetActor()))
		{
			Guard->ProvokeByPrisoner(this);
		}
		else if (ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(HitResult.GetActor()))
		{
			// F2-10: Never shove or steal cash from a tased / getting-up prisoner on the ground.
			if (TargetPrisoner->IsTased() || TargetPrisoner->IsGettingUp())
			{
				return;
			}
			TargetPrisoner->LaunchCharacter(GetActorForwardVector() * 520.f + FVector(0.f, 0.f, 190.f), true, true);
			if (UCOMP_PrisonerStash* TargetStash = TargetPrisoner->GetStashComponent())
			{
				const FVector DropLoc = TargetPrisoner->GetActorLocation() + TargetPrisoner->GetActorForwardVector() * 60.f;
				const int32 Dropped = TargetStash->DropPersonalCash(0.35f, DropLoc);
				if (Dropped > 0)
				{
					if (APC_PrisonerController* TargetPC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
					{
						TargetPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri sana vurdu! Cebinden para düştü!")), ENotifySeverity::Danger);
					}
					if (APC_PrisonerController* MyPC = Cast<APC_PrisonerController>(GetController()))
					{
						MyPC->Client_ShowStatusMessage(FText::FromString(TEXT("Darbe! Rakibin cebinden para düştü!")), ENotifySeverity::Success);
					}
				}
			}
		}
	}
}

void ACH_Prisoner::Server_AttachCarriedActor_Implementation(AActor* TargetActor)
{
	// F1-08: Server-authoritative validation: class whitelist, distance <= 250cm, and not already carried
	if (!TargetActor || TargetActor == this || CarriedActor || !CarryAttachPoint)
	{
		return;
	}

	if (TargetActor->GetAttachParentActor() != nullptr)
	{
		return;
	}

	const bool bAllowedCarryable =
		TargetActor->IsA<AItemPickupActor>()
		|| TargetActor->IsA<AHarvestBundlePickup>()
		|| TargetActor->IsA<ACaveAbsurdPropActor>()
		|| TargetActor->IsA<ACaughtSeaActor>()
		|| TargetActor->ActorHasTag(FName(TEXT("Carryable")));
	if (!bAllowedCarryable)
	{
		return;
	}

	if (FVector::DistSquared(GetActorLocation(), TargetActor->GetActorLocation()) > FMath::Square(250.f))
	{
		return;
	}

	CarriedActor = TargetActor;
	TargetActor->SetReplicateMovement(false);
	TargetActor->AttachToComponent(CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
}

void ACH_Prisoner::Server_DropCarriedActor_Implementation()
{
	if (!CarriedActor)
	{
		return;
	}

	CarriedActor->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	CarriedActor->SetReplicateMovement(true);
	CarriedActor = nullptr;
}
