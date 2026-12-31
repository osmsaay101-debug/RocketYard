// ACH_Prisoner: input setup and handlers (split out of CH_Prisoner.cpp in F3-08)
#include "Player/CH_Prisoner.h"
#include "Activities/Instrument.h"
#include "Camera/CameraComponent.h"
#include "Activities/DormFixture.h"
#include "Activities/SeatedGameTable.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/RollingLog.h"

#include "Core/RYUseKeys.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_ProximityVoice.h"
#include "Player/COMP_Stamina.h"
#include "Tactile/RYTactileComponent.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Engine/LocalPlayer.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Misc/ConfigCacheIni.h"
#include "UI/WBP_Guide.h"
#include "UI/WBP_MainHUDBase.h"
#include "GameFramework/PlayerController.h"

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
			EnhancedInput->BindAction(InteractAction, ETriggerEvent::Started, InteractionComponent.Get(), &UCOMP_PrisonerInteraction::HandleInteract);
			EnhancedInput->BindAction(InteractAction, ETriggerEvent::Completed, InteractionComponent.Get(), &UCOMP_PrisonerInteraction::HandleInteractRelease);
		}
		if (ShoveAction)
		{
			EnhancedInput->BindAction(ShoveAction, ETriggerEvent::Started, InteractionComponent.Get(), &UCOMP_PrisonerInteraction::HandleHoldKey);
		}
		if (ToolSlot1Action)
		{
			EnhancedInput->BindAction(ToolSlot1Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot1);
		}
		if (ToolSlot2Action)
		{
			EnhancedInput->BindAction(ToolSlot2Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot2);
		}
		if (ToolSlot3Action)
		{
			EnhancedInput->BindAction(ToolSlot3Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot3);
		}
		if (ToolSlot5Action)
		{
			EnhancedInput->BindAction(ToolSlot5Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot5);
		}
		if (ToolSlot6Action)
		{
			EnhancedInput->BindAction(ToolSlot6Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot6);
		}
		if (ToolSlot8Action)
		{
			EnhancedInput->BindAction(ToolSlot8Action, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleEquipSlot8);
		}
		if (ToolHolsterAction)
		{
			EnhancedInput->BindAction(ToolHolsterAction, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleHolster);
		}
		if (FlashlightToggleAction)
		{
			EnhancedInput->BindAction(FlashlightToggleAction, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleToggleFlashlight);
		}
		if (PrimaryUseAction)
		{
			EnhancedInput->BindAction(PrimaryUseAction, ETriggerEvent::Started, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandlePrimaryUse);
			EnhancedInput->BindAction(PrimaryUseAction, ETriggerEvent::Completed, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandlePrimaryUseRelease);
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
		if (CrouchAction)
		{
			EnhancedInput->BindAction(CrouchAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleCrouchStart);
			EnhancedInput->BindAction(CrouchAction, ETriggerEvent::Completed, this, &ACH_Prisoner::HandleCrouchStop);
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
		PlayerInputComponent->BindKey(EKeys::V, IE_Pressed, VoiceComponent.Get(), &UCOMP_ProximityVoice::HandleVoicePTTStart);
		PlayerInputComponent->BindKey(EKeys::V, IE_Released, VoiceComponent.Get(), &UCOMP_ProximityVoice::HandleVoicePTTStop);
		PlayerInputComponent->BindKey(EKeys::CapsLock, IE_Pressed, this, &ACH_Prisoner::HandleGuideKey); // G-291
		// G-53: a tied rocket chair
		PlayerInputComponent->BindKey(RYUseKeys::UntieKey(), IE_Pressed, InteractionComponent.Get(), &UCOMP_PrisonerInteraction::HandleUntieKey);
		// G-103: lets go of what is in the hands
		PlayerInputComponent->BindKey(RYUseKeys::DropKey(), IE_Pressed, CarryComponent.Get(), &UCOMP_PrisonerCarry::HandleDropKeyDown);
		PlayerInputComponent->BindKey(RYUseKeys::DropKey(), IE_Released, CarryComponent.Get(), &UCOMP_PrisonerCarry::HandleDropKeyUp); // G-156: held = thrown
		PlayerInputComponent->BindKey(EKeys::Seven, IE_Pressed, SmokingComponent.Get(), &UCOMP_Smoking::HandleKey); // G-126
		PlayerInputComponent->BindKey(EKeys::Seven, IE_Released, SmokingComponent.Get(), &UCOMP_Smoking::HandleKeyRelease); // G-142
		PlayerInputComponent->BindKey(EKeys::R, IE_Released, SmokingComponent.Get(), &UCOMP_Smoking::HandleAshKeyRelease); // G-174: pressed: HandleStationKey
		// right mouse button (the second hand at a tactile station)
		PlayerInputComponent->BindKey(EKeys::RightMouseButton, IE_Pressed, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleSecondaryUse);
		PlayerInputComponent->BindKey(EKeys::RightMouseButton, IE_Released, ToolsComponent.Get(), &UCOMP_PrisonerTools::HandleSecondaryUseRelease);
		PlayerInputComponent->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &ACH_Prisoner::HandleWheelUp);
		PlayerInputComponent->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &ACH_Prisoner::HandleWheelDown);
		PlayerInputComponent->BindKey(EKeys::R, IE_Pressed, this, &ACH_Prisoner::HandleStationKey); // G-168
		PlayerInputComponent->BindKey(EKeys::X, IE_Pressed, this, &ACH_Prisoner::HandleStationKey);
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
	EnsureBoolAction(ToolSlot5Action);
	EnsureBoolAction(ToolSlot6Action);
	EnsureBoolAction(ToolSlot8Action);
	EnsureBoolAction(ToolHolsterAction);
	EnsureBoolAction(FlashlightToggleAction);
	EnsureBoolAction(PrimaryUseAction);
	EnsureBoolAction(CameraToggleAction);
	EnsureBoolAction(SprintAction);
	EnsureBoolAction(CrouchAction);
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
		Context->MapKey(InteractAction, RYUseKeys::KeyOf(ERYUse::Use));
		Context->MapKey(ShoveAction, RYUseKeys::KeyOf(ERYUse::Ride));
		Context->MapKey(ToolSlot1Action, EKeys::One);
		Context->MapKey(ToolSlot2Action, EKeys::Two);
		Context->MapKey(ToolSlot3Action, EKeys::Three);
		Context->MapKey(ToolSlot5Action, EKeys::Five);
		Context->MapKey(ToolSlot6Action, EKeys::Six);
		Context->MapKey(ToolSlot8Action, EKeys::Eight);
		Context->MapKey(ToolHolsterAction, EKeys::Zero);
		Context->MapKey(FlashlightToggleAction, EKeys::T); // G-111: the only key of the headlamp; 4 is free
		Context->MapKey(PrimaryUseAction, EKeys::LeftMouseButton);
		Context->MapKey(CameraToggleAction, EKeys::C); // V is push-to-talk
		Context->MapKey(SprintAction, EKeys::LeftShift);
		Context->MapKey(CrouchAction, EKeys::LeftControl); // hold to crouch (C is the camera)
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

void ACH_Prisoner::HandleMove(const FInputActionValue& Value)
{
	if (bIsTased)
	{
		return;
	}
	const FVector2D MovementVector = Value.Get<FVector2D>();
	if (ATuktuk* Tuktuk = ATuktuk::RiddenBy(this))
	{
		if (Tuktuk->IsDriver(this))
		{
			Tuktuk->AddLocalWish(MovementVector); // G-79
		}
		return;
	}
	if (ARollingLog* Log = ARollingLog::RiddenBy(this))
	{
		Log->AddLocalWish(MovementVector); // G-361
		return;
	}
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
		const float Zoom = FirstPersonCamera ? FMath::Clamp(FirstPersonCamera->FieldOfView / 50.f, 0.1f, 1.f) : 1.f; // G-330: through the binoculars a small move is a large one
		const FVector2D Look(LookAxisVector.X * MouseSensitivity * Zoom, LookAxisVector.Y * MouseSensitivity * Zoom * (bInvertMouseY ? -1.f : 1.f));
		if (TactileComponent && TactileComponent->LocalTakeLook(FVector2D(Look.X, -Look.Y)))
		{
			return; // G-120: the mouse moves the hand at the work, not the view (the mapping's Y points down)
		}
		AddControllerYawInput(Look.X);
		AddControllerPitchInput(Look.Y);
	}
}

void ACH_Prisoner::HandleWheelUp()
{
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController()); PC && PC->ScrollFindChoice(1))
	{
		return; // G-174
	}
	if (TactileComponent)
	{
		TactileComponent->LocalScroll(1);
	}
}

void ACH_Prisoner::HandleWheelDown()
{
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController()); PC && PC->ScrollFindChoice(-1))
	{
		return; // G-174
	}
	if (TactileComponent)
	{
		TactileComponent->LocalScroll(-1);
	}
}

void ACH_Prisoner::HandleStationKey(FKey Key)
{
	if (TactileComponent && TactileComponent->LocalKey(Key))
	{
		return;
	}
	// G-174: no station wants it: the ashtray, or a sip of tea at a game table
	if (SmokingComponent && Key == EKeys::R)
	{
		SmokingComponent->HandleAshKey();
	}
	else if (SmokingComponent && Key == EKeys::X)
	{
		SmokingComponent->HandleTeaKey();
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

void ACH_Prisoner::SetInvertMouseY(bool bInvert)
{
	bInvertMouseY = bInvert;
	if (GConfig)
	{
		GConfig->SetBool(TEXT("/Script/RocketYard.Settings"), TEXT("InvertMouseY"), bInvertMouseY, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}

void ACH_Prisoner::HandleToggleCamera()
{
	if (!ASeatedGameTable::SatOn(this) && !(ADormFixture::SatOn(this) && bIsThirdPerson) // G-249: from his own eyes the bed looks empty
		&& !(TactileComponent && TactileComponent->LocalKey(EKeys::C))) // G-128: the view over a game table stands still
	{
		ToggleCameraPerspective();
	}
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
	if (ASeatedGameTable* Table = ASeatedGameTable::SatOn(this)) // G-174: at a game table the same key opens and closes its card
	{
		Table->LocalToggleInfo();
		return;
	}
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController()))
	{
		PC->ToggleInventoryUI();
	}
}

void ACH_Prisoner::HandleGuideKey()
{
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetController());
	if (UWBP_Guide* Guide = PC && PC->GetActiveHUD() ? PC->GetActiveHUD()->GetGuide() : nullptr)
	{
		Guide->Toggle();
	}
}

void ACH_Prisoner::HandleTogglePauseMenu()
{
	if (TactileComponent && TactileComponent->GetActiveStation() && !ARYInstrument::InArms(this)) // G-358: the bağlama is something he carries
	{
		TactileComponent->LocalRequestEnd(); // G-15: [Esc] steps back from the station first
		return;
	}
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
