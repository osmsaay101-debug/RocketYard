#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveRubbleBlocker.h"
#include "Core/InteractableInterface.h"
#include "Core/PC_PrisonerController.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"

ACH_Prisoner::ACH_Prisoner()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(GetCapsuleComponent());
	FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f));
	FirstPersonCamera->bUsePawnControlRotation = true;

	StashComponent = CreateDefaultSubobject<UCOMP_PrisonerStash>(TEXT("StashComponent"));

	CarryAttachPoint = CreateDefaultSubobject<USceneComponent>(TEXT("CarryAttachPoint"));
	CarryAttachPoint->SetupAttachment(FirstPersonCamera);
	CarryAttachPoint->SetRelativeLocation(FVector(90.f, 0.f, -20.f));

	// First-person 3D Pickaxe held in right hand for swinging at mine side walls with Left Click
	PickaxePivot = CreateDefaultSubobject<USceneComponent>(TEXT("PickaxePivot"));
	PickaxePivot->SetupAttachment(FirstPersonCamera);
	PickaxePivot->SetRelativeLocation(PickaxeRestLocation);
	PickaxePivot->SetRelativeRotation(PickaxeRestRotation);

	PickaxeHandleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PickaxeHandleMesh"));
	PickaxeHandleMesh->SetupAttachment(PickaxePivot);
	PickaxeHandleMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PickaxeHandleMesh->SetCastShadow(false);

	PickaxeHeadMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PickaxeHeadMesh"));
	PickaxeHeadMesh->SetupAttachment(PickaxePivot);
	PickaxeHeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PickaxeHeadMesh->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylMesh.Succeeded())
	{
		PickaxeHandleMesh->SetStaticMesh(CylMesh.Object);
		PickaxeHandleMesh->SetRelativeLocation(FVector(0.f, 0.f, 12.f));
		PickaxeHandleMesh->SetRelativeScale3D(FVector(0.04f, 0.04f, 0.56f));
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeMesh.Succeeded())
	{
		PickaxeHeadMesh->SetStaticMesh(CubeMesh.Object);
		PickaxeHeadMesh->SetRelativeLocation(FVector(4.f, 0.f, 38.f));
		PickaxeHeadMesh->SetRelativeRotation(FRotator(0.f, 0.f, 0.f));
		PickaxeHeadMesh->SetRelativeScale3D(FVector(0.36f, 0.055f, 0.075f));
	}

	if (USkeletalMeshComponent* CharMesh = GetMesh())
	{
		CharMesh->SetRelativeLocation(FVector(0.f, 0.f, -88.f));
		CharMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
		CharMesh->SetOwnerNoSee(true);
		CharMesh->bCastHiddenShadow = true;

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> PrisonerMeshFinder(TEXT("/Game/Art/Characters/Rigged/SK_Prisoner_V2.SK_Prisoner_V2"));
		if (PrisonerMeshFinder.Succeeded())
		{
			CharMesh->SetSkeletalMesh(PrisonerMeshFinder.Object);
		}
	}

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V2_Idle.Anim_Prisoner_V2_Idle"));
	if (IdleFinder.Succeeded()) { IdleAnim = IdleFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V2_Walk.Anim_Prisoner_V2_Walk"));
	if (WalkFinder.Succeeded()) { WalkAnim = WalkFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V2_Run.Anim_Prisoner_V2_Run"));
	if (RunFinder.Succeeded()) { RunAnim = RunFinder.Object; }
}

void ACH_Prisoner::BeginPlay()
{
	Super::BeginPlay();

	EnsureFallbackInputSetup();
	ApplyDefaultInputMappingContext();

	// Prefer K3's real stylized PBR SM_Tool_PickAxe when available under /Game/Art/Tools/
	UStaticMesh* RealPickaxe = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/Tools/SM_Tool_PickAxe.SM_Tool_PickAxe"));
	if (RealPickaxe && PickaxeHeadMesh)
	{
		PickaxeHeadMesh->SetStaticMesh(RealPickaxe);
		PickaxeHeadMesh->SetRelativeLocation(FVector(0.f, 0.f, 0.f));
		PickaxeHeadMesh->SetRelativeRotation(FRotator(0.f, 0.f, 0.f));
		PickaxeHeadMesh->SetRelativeScale3D(FVector(0.85f));
		if (PickaxeHandleMesh)
		{
			PickaxeHandleMesh->SetVisibility(false, true);
		}
	}
	else
	{
		if (PickaxeHandleMesh)
		{
			if (UMaterialInterface* WoodMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/Materials/M_Dorm_WoodWorn.M_Dorm_WoodWorn")))
			{
				PickaxeHandleMesh->SetMaterial(0, WoodMat);
			}
		}
		if (PickaxeHeadMesh)
		{
			if (UMaterialInterface* IronMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/Materials/M_Dorm_RustyIron.M_Dorm_RustyIron")))
			{
				PickaxeHeadMesh->SetMaterial(0, IronMat);
			}
		}
	}
}

void ACH_Prisoner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && StashComponent)
	{
		StashComponent->TickOxygen(DeltaSeconds);
	}

	UpdatePickaxeAnimation(DeltaSeconds);
	UpdateLocomotionAnimation();
}

void ACH_Prisoner::UpdateLocomotionAnimation()
{
	USkeletalMeshComponent* CharMesh = GetMesh();
	if (!CharMesh || !CharMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	const float Speed2D = GetVelocity().Size2D();
	UAnimSequence* DesiredAnim = IdleAnim;
	if (Speed2D >= 420.f && RunAnim)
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
		CharMesh->PlayAnimation(DesiredAnim, true);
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
		if (DigSwingAction)
		{
			EnhancedInput->BindAction(DigSwingAction, ETriggerEvent::Started, this, &ACH_Prisoner::HandleDigSwing);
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
	if (!DigSwingAction)
	{
		UInputAction* Action = NewObject<UInputAction>(this);
		Action->ValueType = EInputActionValueType::Boolean;
		DigSwingAction = Action;
	}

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
		Context->MapKey(DigSwingAction, EKeys::LeftMouseButton);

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
		AddControllerYawInput(LookAxisVector.X);
		AddControllerPitchInput(LookAxisVector.Y);
	}
}

void ACH_Prisoner::HandleInteract()
{
	Server_TryInteract();
}

void ACH_Prisoner::HandleShove()
{
	Server_MeleeShove();
}

void ACH_Prisoner::HandleDigSwing()
{
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Now - LastPickaxeSwingTime < PickaxeCooldown)
	{
		return;
	}
	LastPickaxeSwingTime = Now;
	PickaxeSwingAnimTimer = PickaxeSwingDuration;
	Server_PickaxeSwing();
}

void ACH_Prisoner::UpdatePickaxeAnimation(float DeltaSeconds)
{
	if (!PickaxePivot)
	{
		return;
	}

	if (PickaxeSwingAnimTimer > 0.f)
	{
		PickaxeSwingAnimTimer = FMath::Max(0.f, PickaxeSwingAnimTimer - DeltaSeconds);
		const float Progress = 1.f - (PickaxeSwingAnimTimer / FMath::Max(0.01f, PickaxeSwingDuration));

		// Snappy 3-stage pickaxe chop: quick wind-up (0..0.22), fast downward strike (0.22..0.52), ease-out recover (0.52..1.0)
		float PitchOffset = 0.f;
		float FwdOffset = 0.f;
		if (Progress < 0.22f)
		{
			const float T = Progress / 0.22f;
			PitchOffset = FMath::Lerp(0.f, 34.f, T);
			FwdOffset = FMath::Lerp(0.f, -8.f, T);
		}
		else if (Progress < 0.52f)
		{
			const float T = (Progress - 0.22f) / 0.30f;
			PitchOffset = FMath::Lerp(34.f, -62.f, T * T);
			FwdOffset = FMath::Lerp(-8.f, 18.f, T);
		}
		else
		{
			const float T = (Progress - 0.52f) / 0.48f;
			const float Ease = 1.f - FMath::Pow(1.f - T, 2.f);
			PitchOffset = FMath::Lerp(-62.f, 0.f, Ease);
			FwdOffset = FMath::Lerp(18.f, 0.f, Ease);
		}

		PickaxePivot->SetRelativeLocation(PickaxeRestLocation + FVector(FwdOffset, 0.f, FwdOffset * -0.25f));
		PickaxePivot->SetRelativeRotation(PickaxeRestRotation + FRotator(PitchOffset, 0.f, 0.f));
	}
	else
	{
		PickaxePivot->SetRelativeLocation(PickaxeRestLocation);
		PickaxePivot->SetRelativeRotation(PickaxeRestRotation);
	}
}

void ACH_Prisoner::Multicast_PlayPickaxeSwing_Implementation()
{
	if (!IsLocallyControlled())
	{
		PickaxeSwingAnimTimer = PickaxeSwingDuration;
	}
}

void ACH_Prisoner::Server_PickaxeSwing_Implementation()
{
	if (!FirstPersonCamera || !GetWorld())
	{
		return;
	}

	Multicast_PlayPickaxeSwing();

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (GetControlRotation().Vector() * PickaxeRange);

	FHitResult HitResult;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PickaxeSwingTrace), false);
	Params.AddIgnoredActor(this);

	if (!GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Visibility, Params))
	{
		return;
	}

	AActor* HitActor = HitResult.GetActor();
	if (ACaveCarvableWall* CarveWall = Cast<ACaveCarvableWall>(HitActor))
	{
		CarveWall->HandlePickaxeCarve(GetController(), HitResult.ImpactPoint, HitResult.ImpactNormal);
		return;
	}

	if (ACaveDiggableGrid* Grid = Cast<ACaveDiggableGrid>(HitActor))
	{
		// Only side walls are diggable! Reject floor & ceiling hits (|Normal.Z| > 0.65)
		if (FMath::Abs(HitResult.ImpactNormal.Z) > 0.65f)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Zemin ve tavan kazilamaz — sadece yan duvarlari kaz!")));
			}
			return;
		}
		Grid->HandlePickaxeHit(GetController(), HitResult.ImpactPoint, HitResult.ImpactNormal);
		return;
	}

	if (ACaveRubbleBlocker* Rubble = Cast<ACaveRubbleBlocker>(HitActor))
	{
		IInteractableInterface::Execute_Interact(Rubble, GetController());
	}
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
