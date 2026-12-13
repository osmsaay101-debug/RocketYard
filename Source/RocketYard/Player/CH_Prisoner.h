#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "CH_Prisoner.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UCOMP_PrisonerStash;
class USceneComponent;
class UStaticMeshComponent;
class UStaticMesh;
class USpotLightComponent;
class USoundAttenuation;
class UVOIPTalker;
class UInputMappingContext;
class UInputAction;
class UAnimSequence;
class ACaughtSeaActor;
class AFishingBobber;
struct FInputActionValue;

UCLASS()
class ROCKETYARD_API ACH_Prisoner : public ACharacter
{
	GENERATED_BODY()

public:
	ACH_Prisoner();

	virtual void BeginPlay() override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void Jump() override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerStash* GetStashComponent() const { return StashComponent; }

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Interaction")
	void Server_TryInteract();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Chaos")
	void Server_MeleeShove();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayShoveAnim();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_AttachCarriedActor(AActor* TargetActor);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_DropCarriedActor();

	/** 0=Empty, 1=PickAxe, 2=Hoe, 3=FishingRod, 4=Flashlight */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_EquipToolSlot(int32 NewSlot);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_ToggleFlashlight();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_SwingTool();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_FlipPickAxeMode();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_CastFishingLine(float ChargeAlpha);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_ReelFishingLine();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Fishing")
	void Server_SetFishingReelHeld(bool bHeld);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Fishing")
	void Server_SlapHeldFish();

	void PickupFloppingFish(ACaughtSeaActor* Fish);
	void AttachCatchMeshToView(ACaughtSeaActor* Fish);
	void ClearHeldFloppingFish(ACaughtSeaActor* Fish);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	AFishingBobber* GetActiveFishingBobber() const { return ActiveFishingBobber.Get(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	ACaughtSeaActor* GetHeldFloppingFish() const { return HeldFloppingFish.Get(); }

	FVector GetFishingRodTipWorldLocation() const;
	void ClearActiveBobber(AFishingBobber* Bobber);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Camera")
	void ToggleCameraPerspective();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Camera")
	bool IsThirdPerson() const { return bIsThirdPerson; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tools")
	int32 GetEquippedToolSlot() const { return EquippedToolSlot; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Tools")
	bool IsPickAxeInAxeMode() const { return bPickAxeInAxeMode; }

	/** Tool Upgrade System (LV. 1 -> LV. 5): 0=PickAxe, 1=Hoe, 2=FishingRod, 3=Flashlight */
	static constexpr int32 MaxToolLevel = 5;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	int32 GetToolLevel(int32 ToolIndex) const;

	static void GetUpgradeCostForNextLevel(int32 CurrentLevel, int32& OutWood, int32& OutMetal, int32& OutCash);

	bool CanAffordToolUpgrade(int32 ToolIndex, int32& OutHaveWood, int32& OutHaveMetal, int32& OutHaveCash) const;

	UStaticMesh* GetToolPreviewMesh(int32 ToolIndex, UStaticMesh*& OutOptionalReelMesh) const;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Upgrades")
	void Server_UpgradeTool(int32 ToolIndex);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetPickAxePowerMultiplier() const { return 1.0f + (GetToolLevel(0) - 1) * 0.30f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetHoeYieldBonusChance() const { return (GetToolLevel(1) - 1) * 0.15f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetFishingSweetSpotBonus() const { return (GetToolLevel(2) - 1) * 0.04f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetFlashlightRangeMultiplier() const { return 1.0f + (GetToolLevel(3) - 1) * 0.35f; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Combat")
	void ApplyTaserStun(float DurationSeconds = 3.5f);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Combat")
	bool IsTased() const { return bIsTased; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	float GetHealthPercent() const { return MaxHealth > 0.f ? FMath::Clamp(CurrentHealth / MaxHealth, 0.f, 1.f) : 1.f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	float GetStaminaPercent() const { return MaxStamina > 0.f ? FMath::Clamp(CurrentStamina / MaxStamina, 0.f, 1.f) : 1.f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	bool IsStaminaExhausted() const { return bStaminaExhausted; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Vitals")
	void ApplyHealthDamage(float Amount);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Settings")
	float GetMouseSensitivity() const { return MouseSensitivity; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Settings")
	void SetMouseSensitivity(float NewSensitivity);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	bool IsOpenMicEnabled() const { return bOpenMicEnabled; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Voice")
	void SetOpenMicEnabled(bool bEnableOpenMic);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	bool IsVoiceTransmitting() const { return bOpenMicEnabled || bVoicePTTActive; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<USpringArmComponent> ThirdPersonBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<UCameraComponent> ThirdPersonCamera;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Camera")
	bool bIsThirdPerson = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerStash> StashComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<USceneComponent> CarryAttachPoint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> EquippedToolMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> ToolReelMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TArray<TObjectPtr<UStaticMeshComponent>> EquippedUpgradeAttachments;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<USpotLightComponent> FlashlightBeam;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Voice")
	TObjectPtr<UVOIPTalker> ProximityVOIPTalker;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> ProximityVoiceAttenuation;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> ToolMesh_PickAxe;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> ToolMesh_Hoe;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> ToolMesh_FishingRod;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> ToolMesh_FishingReel;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> ToolMesh_Flashlight;

	UPROPERTY(ReplicatedUsing = OnRep_EquippedTool, BlueprintReadOnly, Category = "RocketYard|Tools")
	int32 EquippedToolSlot = 1;

	UPROPERTY(ReplicatedUsing = OnRep_FlashlightOn, BlueprintReadOnly, Category = "RocketYard|Tools")
	bool bFlashlightOn = false;

	/** true = Axe blade forward (woodcutting), false = Pick spike forward (mining) */
	UPROPERTY(ReplicatedUsing = OnRep_PickAxeMode, BlueprintReadOnly, Category = "RocketYard|Tools")
	bool bPickAxeInAxeMode = true;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<AFishingBobber> ActiveFishingBobber;

	UPROPERTY(ReplicatedUsing = OnRep_HeldFloppingFish, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACaughtSeaActor> HeldFloppingFish;

	UFUNCTION()
	void OnRep_HeldFloppingFish();

	UFUNCTION()
	void OnRep_EquippedTool();

	UFUNCTION()
	void OnRep_FlashlightOn();

	UFUNCTION()
	void OnRep_PickAxeMode();

	void RefreshEquippedToolVisuals();
	void TriggerToolSwing();
	void UpdateToolSwing(float DeltaSeconds);

	float ToolSwingTimer = 0.f;
	float ToolFlipTimer = 0.f;
	float FlipStartYaw = -14.f;
	float FlipTargetYaw = -14.f;
	bool bChargingCast = false;
	float CastChargeAlpha = 0.f;
	float ReelSpinAngle = 0.f;
	FVector BaseToolRelLoc = FVector(46.f, 22.f, -26.f);
	FRotator BaseToolRelRot = FRotator(12.f, -15.f, 0.f);

	UPROPERTY(ReplicatedUsing = OnRep_IsTased, BlueprintReadOnly, Category = "RocketYard|Combat")
	bool bIsTased = false;

	UFUNCTION()
	void OnRep_IsTased();

	float TaseStunTimer = 0.f;
	float TaseCameraAlpha = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<AActor> CarriedActor;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Interaction")
	float InteractRange = 250.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Chaos")
	float ShoveRange = 180.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputMappingContext> DefaultMappingContext;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> JumpAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> InteractAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ShoveAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot1Action;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot2Action;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot3Action;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot4Action;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolHolsterAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> FlashlightToggleAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> PrimaryUseAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> FlipToolAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float WalkSpeed = 340.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float SprintSpeed = 640.f;

	UPROPERTY(ReplicatedUsing = OnRep_ToolLevels, BlueprintReadOnly, Category = "RocketYard|Upgrades")
	TArray<int32> ToolLevels;

	UFUNCTION()
	void OnRep_ToolLevels();

	void ApplyToolLevelEffects();

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float CurrentHealth = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float MaxHealth = 100.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Vitals")
	float CurrentStamina = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float MaxStamina = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float StaminaDrainRate = 24.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float StaminaRegenRate = 18.f;

	bool bWantsToSprint = false;
	bool bStaminaExhausted = false;
	float TimeSinceLastDamage = 999.f;
	float StaminaRegenDelayTimer = 0.f;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Movement")
	void Server_SetSprinting(bool bNewSprinting);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> CameraToggleAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> SprintAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> InventoryToggleAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> IdleAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> WalkAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> RunAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> JumpAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> CarryAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ShoveAnim;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ActiveLocomotionAnim;

	float ShoveAnimTimer = 0.f;

	void UpdateLocomotionAnimation(float DeltaSeconds);
	void EnsureFallbackInputSetup();
	void ApplyDefaultInputMappingContext();
	void HandleMove(const FInputActionValue& Value);
	void HandleLook(const FInputActionValue& Value);
	void HandleInteract();
	void HandleShove();
	void HandleEquipSlot1();
	void HandleEquipSlot2();
	void HandleEquipSlot3();
	void HandleEquipSlot4();
	void HandleHolster();
	void HandleToggleFlashlight();
	void HandlePrimaryUse();
	void HandlePrimaryUseRelease();
	void HandleFlipTool();
	void HandleToggleCamera();
	void HandleSprintStart();
	void HandleSprintStop();
	void HandleToggleInventory();
	void HandleTogglePauseMenu();
	void HandleVoicePTTStart();
	void HandleVoicePTTStop();
	void SetupProximityVoice();

	float MouseSensitivity = 1.0f;
	bool bOpenMicEnabled = false;
	bool bVoicePTTActive = false;
	void ApplyCameraPerspective();
};
