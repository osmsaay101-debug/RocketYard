#include "Player/CH_Prisoner.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "Player/COMP_PrisonerStash.h"
#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Cave/CaveEntrancePortalActor.h"
#include "Core/InteractableInterface.h"
#include "EngineUtils.h"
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
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"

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
	FlashlightBeam->SetRelativeLocation(FVector(42.f, 18.f, -12.f));
	FlashlightBeam->SetIntensityUnits(ELightUnits::Lumens);
	FlashlightBeam->SetIntensity(18000.f);
	FlashlightBeam->SetAttenuationRadius(3400.f);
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
}

void ACH_Prisoner::BeginPlay()
{
	Super::BeginPlay();

	EnsureFallbackInputSetup();
	ApplyDefaultInputMappingContext();
	ApplyCameraPerspective();
	RefreshEquippedToolVisuals();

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

	// DEV STARTER KIT - active until release: 100 Wood, 100 MetalSupport, 100 Tallow, $500
	if (HasAuthority() && StashComponent)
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
}

void ACH_Prisoner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && StashComponent)
	{
		StashComponent->TickOxygen(DeltaSeconds);
	}

	if (HasAuthority() && bIsTased)
	{
		TaseStunTimer -= DeltaSeconds;
		if (TaseStunTimer <= 0.f)
		{
			bIsTased = false;
			if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
			{
				MoveComp->SetMovementMode(MOVE_Walking);
			}
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ayaga kalktin! Gardiyandan uzaklas!")));
			}
		}
	}

	// Smoothly drop camera to ground with electric shake when tased, then stand back up
	const float TargetTaseAlpha = bIsTased ? 1.f : 0.f;
	if (!FMath::IsNearlyEqual(TaseCameraAlpha, TargetTaseAlpha, 0.001f) || bIsTased)
	{
		TaseCameraAlpha = FMath::FInterpTo(TaseCameraAlpha, TargetTaseAlpha, DeltaSeconds, bIsTased ? 10.f : 5.f);
		if (FirstPersonCamera)
		{
			const float TimeSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			const float Jitter = bIsTased ? (FMath::Sin(TimeSec * 52.f) * 3.8f) : 0.f;
			const float CamZ = FMath::Lerp(64.f, -34.f, TaseCameraAlpha);
			FirstPersonCamera->SetRelativeLocation(FVector(0.f, Jitter * 0.5f, CamZ));
			FirstPersonCamera->SetRelativeRotation(FRotator(0.f, 0.f, FMath::Lerp(0.f, 52.f, TaseCameraAlpha) + Jitter));
		}
	}

	UpdateLocomotionAnimation(DeltaSeconds);
	UpdateToolSwing(DeltaSeconds);

	if (HasAuthority())
	{
		TimeSinceLastDamage += DeltaSeconds;
		if (TimeSinceLastDamage >= 4.0f && CurrentHealth < MaxHealth && !bIsTased)
		{
			CurrentHealth = FMath::Min(MaxHealth, CurrentHealth + 3.5f * DeltaSeconds);
		}
	}

	// Stamina drain while sprinting & smooth regen after short recovery delay
	{
		StaminaRegenDelayTimer = FMath::Max(0.f, StaminaRegenDelayTimer - DeltaSeconds);
		const float Speed2D = GetVelocity().Size2D();
		const bool bActivelySprinting = bWantsToSprint && !bStaminaExhausted && !bIsTased && Speed2D > 80.f;
		if (bActivelySprinting)
		{
			CurrentStamina = FMath::Max(0.f, CurrentStamina - StaminaDrainRate * DeltaSeconds);
			StaminaRegenDelayTimer = 0.75f;
			if (CurrentStamina <= 0.f)
			{
				bStaminaExhausted = true;
				if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
				{
					MoveComp->MaxWalkSpeed = WalkSpeed;
				}
				Server_SetSprinting(false);
			}
		}
		else if (StaminaRegenDelayTimer <= 0.f)
		{
			CurrentStamina = FMath::Min(MaxStamina, CurrentStamina + StaminaRegenRate * DeltaSeconds);
			if (bStaminaExhausted && CurrentStamina >= MaxStamina * 0.20f)
			{
				bStaminaExhausted = false;
				if (bWantsToSprint && !bIsTased)
				{
					if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
					{
						MoveComp->MaxWalkSpeed = SprintSpeed;
					}
					Server_SetSprinting(true);
				}
			}
		}
	}
}

void ACH_Prisoner::Jump()
{
	if (!bIsTased && !bStaminaExhausted && CanJump())
	{
		CurrentStamina = FMath::Max(0.f, CurrentStamina - 10.f);
		StaminaRegenDelayTimer = 0.65f;
		if (CurrentStamina <= 0.f)
		{
			bStaminaExhausted = true;
			if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
			{
				MoveComp->MaxWalkSpeed = WalkSpeed;
			}
			Server_SetSprinting(false);
		}
	}
	Super::Jump();
}

void ACH_Prisoner::UpdateLocomotionAnimation(float DeltaSeconds)
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (!CharMesh || !CharMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	// Let one-shot Shove animation finish cleanly before resuming locomotion
	if (ShoveAnimTimer > 0.f)
	{
		ShoveAnimTimer = FMath::Max(0.f, ShoveAnimTimer - DeltaSeconds);
		return;
	}

	const bool bIsFalling = GetCharacterMovement() && GetCharacterMovement()->IsFalling();
	const float Speed2D = GetVelocity().Size2D();
	UAnimSequence* DesiredAnim = IdleAnim;
	bool bShouldLoop = true;

	if (bIsFalling && JumpAnim)
	{
		DesiredAnim = JumpAnim;
		bShouldLoop = false;
	}
	else if (CarriedActor != nullptr && CarryAnim)
	{
		DesiredAnim = CarryAnim;
	}
	else if (Speed2D >= 460.f && RunAnim)
	{
		DesiredAnim = RunAnim;
	}
	else if (Speed2D >= 15.f && WalkAnim)
	{
		DesiredAnim = WalkAnim;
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
		Context->MapKey(CameraToggleAction, EKeys::V);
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
	DOREPLIFETIME(ACH_Prisoner, CurrentHealth);
	DOREPLIFETIME(ACH_Prisoner, ToolLevels);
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
		FlashlightBeam->SetIntensity(18000.f * Mult);
		FlashlightBeam->SetAttenuationRadius(1200.f * Mult);
		FlashlightBeam->SetOuterConeAngle(FMath::Clamp(36.f + (GetToolLevel(3) - 1) * 5.f, 36.f, 58.f));
	}
	RefreshEquippedToolVisuals();
}

void ACH_Prisoner::ApplyHealthDamage(float Amount)
{
	if (!HasAuthority() || Amount <= 0.f)
	{
		return;
	}
	TimeSinceLastDamage = 0.f;
	CurrentHealth = FMath::Clamp(CurrentHealth - Amount, 0.f, MaxHealth);
}

void ACH_Prisoner::ApplyTaserStun(float DurationSeconds)
{
	if (!HasAuthority())
	{
		return;
	}

	bIsTased = true;
	TaseStunTimer = FMath::Max(1.0f, DurationSeconds);

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->StopMovementImmediately();
		MoveComp->DisableMovement();
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("ELEKTROSOK YEDIN! (%.1f sn yerde kaldin!)"), TaseStunTimer)));
	}
}

void ACH_Prisoner::OnRep_IsTased()
{
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		if (bIsTased)
		{
			MoveComp->StopMovementImmediately();
			MoveComp->DisableMovement();
		}
		else
		{
			MoveComp->SetMovementMode(MOVE_Walking);
		}
	}
}

void ACH_Prisoner::HandleMove(const FInputActionValue& Value)
{
	const FVector2D MovementVector = Value.Get<FVector2D>();
	if (Controller)
	{
		AddMovementInput(GetActorForwardVector(), MovementVector.Y);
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
	if (HeldFloppingFish != nullptr)
	{
		Server_SlapHeldFish();
		return;
	}
	Server_TryInteract();
}

void ACH_Prisoner::HandleShove()
{
	Server_MeleeShove();
}

void ACH_Prisoner::Multicast_PlayShoveAnim_Implementation()
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (CharMesh && ShoveAnim)
	{
		ActiveLocomotionAnim = ShoveAnim;
		ShoveAnimTimer = 0.60f;
		CharMesh->PlayAnimation(ShoveAnim, false);
	}
}

void ACH_Prisoner::HandleEquipSlot1() { Server_EquipToolSlot(EquippedToolSlot == 1 ? 0 : 1); }
void ACH_Prisoner::HandleEquipSlot2() { Server_EquipToolSlot(EquippedToolSlot == 2 ? 0 : 2); }
void ACH_Prisoner::HandleEquipSlot3() { Server_EquipToolSlot(EquippedToolSlot == 3 ? 0 : 3); }
void ACH_Prisoner::HandleEquipSlot4() { Server_EquipToolSlot(EquippedToolSlot == 4 ? 0 : 4); }
void ACH_Prisoner::HandleHolster()    { Server_EquipToolSlot(0); }
void ACH_Prisoner::HandleToggleFlashlight() { Server_ToggleFlashlight(); }

void ACH_Prisoner::HandlePrimaryUse()
{
	if (bIsTased)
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
			CurrentStamina = FMath::Max(0.f, CurrentStamina - 7.f);
			StaminaRegenDelayTimer = 0.65f;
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
	if (EquippedToolSlot != 3 || ActiveFishingBobber != nullptr || !GetWorld())
	{
		return;
	}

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

void ACH_Prisoner::AttachCatchMeshToView(ACaughtSeaActor* Fish)
{
	if (!Fish || !FirstPersonCamera)
	{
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
		ToolFlipTimer = 0.22f;
	}
}

void ACH_Prisoner::Server_SwingTool_Implementation()
{
	if ((EquippedToolSlot != 1 && EquippedToolSlot != 2) || !FirstPersonCamera || !GetWorld())
	{
		return;
	}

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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")));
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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyana vurdun! SINIRLENDI, KAC!!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi madeni kazmaz! [R] ile KAZMA tarafina cevir!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")));
				}
			}
			else if (ACaveDiggableGrid* DigGrid = Cast<ACaveDiggableGrid>(HitActor))
			{
				if (!bPickAxeInAxeMode)
				{
					DigGrid->HandlePickaxeHit(GetController(), Hit.GetComponent(), Hit.Item, Hit.ImpactPoint);
				}
				else if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi cevheri kazmaz! [R] ile KAZMA tarafina cevir!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Balta tarafi kayayi kazmaz! [R] ile KAZMA tarafina cevir!")));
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
						PC->Client_ShowStatusMessage(FText::FromString(TEXT("Asansor tabanini kazmak icin [R] ile KAZMA tarafina cevir!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kazma tarafi agaci kesmez! [R] ile BALTA tarafina cevir!")));
				}
			}
			else if (Cast<AFarmCropPlot>(HitActor) || Cast<AFarmMole>(HitActor))
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tarla icin [2] CAPA kullan!")));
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
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Agac kesmek icin [1] BALTA kullan!")));
				}
			}
		}
	}
}

void ACH_Prisoner::Server_EquipToolSlot_Implementation(int32 NewSlot)
{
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
	bWantsToSprint = true;
	if (bStaminaExhausted || CurrentStamina <= 2.f || bIsTased)
	{
		return;
	}
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = SprintSpeed;
	}
	Server_SetSprinting(true);
}

void ACH_Prisoner::HandleSprintStop()
{
	bWantsToSprint = false;
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = WalkSpeed;
	}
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
	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = bNewSprinting ? SprintSpeed : WalkSpeed;
	}
}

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
}

void ACH_Prisoner::RefreshEquippedToolVisuals()
{
	if (EquippedToolMesh)
	{
		// In dev 3rd-person preview mode or while holding a flopping fish, hide held tools completely
		if (bIsThirdPerson || HeldFloppingFish != nullptr)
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
			EquippedToolMesh->AttachToComponent(FirstPersonCamera, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			switch (EquippedToolSlot)
			{
			case 1:
				TargetMesh = ToolMesh_PickAxe;
				BaseToolRelLoc = FVector(42.f, 22.f, -26.f);
				BaseToolRelRot = bPickAxeInAxeMode
					? FRotator(14.f, -14.f, -8.f)
					: FRotator(-14.f, 166.f, 8.f);
				EquippedToolMesh->SetRelativeScale3D(FVector(0.34f));
				break;
			case 2:
				TargetMesh = ToolMesh_Hoe;
				BaseToolRelLoc = FVector(44.f, 22.f, -30.f);
				BaseToolRelRot = FRotator(16.f, -12.f, -6.f);
				EquippedToolMesh->SetRelativeScale3D(FVector(0.28f));
				break;
			case 3:
				TargetMesh = ToolMesh_FishingRod;
				BaseToolRelLoc = FVector(44.f, 22.f, -28.f);
				BaseToolRelRot = FRotator(-20.f, 0.f, -4.f);
				EquippedToolMesh->SetRelativeScale3D(FVector(0.26f));
				break;
			case 4:
				TargetMesh = ToolMesh_Flashlight;
				BaseToolRelLoc = FVector(38.f, 18.f, -16.f);
				BaseToolRelRot = FRotator(-84.f, 0.f, 0.f);
				EquippedToolMesh->SetRelativeScale3D(FVector(0.55f));
				break;
			default:
				TargetMesh = nullptr;
				break;
			}
			EquippedToolMesh->SetStaticMesh(TargetMesh);
			EquippedToolMesh->SetVisibility(TargetMesh != nullptr);
			EquippedToolMesh->SetRelativeLocation(BaseToolRelLoc);
			EquippedToolMesh->SetRelativeRotation(BaseToolRelRot);

			// Show cumulative LV.2..LV.5 3D upgrade attachments directly on the held tool!
			const int32 ToolIdx = EquippedToolSlot - 1;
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

void ACH_Prisoner::Server_TryInteract_Implementation()
{
	if (!FirstPersonCamera)
	{
		return;
	}

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * InteractRange);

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
	Multicast_PlayShoveAnim();

	if (!FirstPersonCamera)
	{
		return;
	}

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * ShoveRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Pawn, Params))
	{
		if (ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(HitResult.GetActor()))
		{
			if (UCOMP_PrisonerStash* TargetStash = TargetPrisoner->GetStashComponent())
			{
				const FVector DropLoc = TargetPrisoner->GetActorLocation() + TargetPrisoner->GetActorForwardVector() * 60.f;
				const int32 Dropped = TargetStash->DropPersonalCash(0.35f, DropLoc);
				if (Dropped > 0)
				{
					if (APC_PrisonerController* TargetPC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
					{
						TargetPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri sana vurdu! Cebinden para düştü!")));
					}
					if (APC_PrisonerController* MyPC = Cast<APC_PrisonerController>(GetController()))
					{
						MyPC->Client_ShowStatusMessage(FText::FromString(TEXT("Darbe! Rakibin cebinden para düştü!")));
					}
				}
			}
		}
	}
}

void ACH_Prisoner::Server_AttachCarriedActor_Implementation(AActor* TargetActor)
{
	if (!TargetActor || CarriedActor || !CarryAttachPoint)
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
