#pragma once

#include "CoreMinimal.h"
#include "Core/AdminTypes.h"
#include "GameFramework/Character.h"
#include "CH_Prisoner.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UCOMP_PrisonerStash;
class UCOMP_Stamina;
class USceneComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UTextRenderComponent;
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
	virtual bool CanJumpInternal_Implementation() const override;
	virtual void OnJumped_Implementation() override;
	virtual void FellOutOfWorld(const class UDamageType& DamageType) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerStash* GetStashComponent() const { return StashComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_Stamina* GetStaminaComponent() const { return StaminaComponent; }

	/** Syncs the legacy BlueprintReadOnly CurrentStamina mirror from UCOMP_Stamina (used by HUD & 2P smoke test). */
	void SyncStaminaMirror(float NewCurrentStamina, bool bNewExhausted);
	void SetMoveSpeed(bool bSprinting);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Interaction")
	void Server_TryInteract();

	/** Shared interaction trace (1st-person, 3rd-person HUD & server all use the exact same body/eye ray and InteractRange). */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Interaction")
	void GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Chaos")
	void Server_MeleeShove();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayShoveAnim();

	/** The pickaxe/hoe blow on the body, for everyone who sees this prisoner from outside */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayToolSwing();

	/** Server: hands behind the head while a guard searches this prisoner */
	void SetHandsUp(bool bNewHandsUp) { bHandsUp = bNewHandsUp; }
	bool IsHandsUp() const { return bHandsUp; }

	/** Server: a guard takes this prisoner to solitary as soon as the stun is over */
	void ArrestAfterStun() { bArrestPending = bIsTased; }
	bool IsArrestPending() const { return bArrestPending; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Vitals")
	void Heal(float Amount);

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

	UFUNCTION(BlueprintPure, Category = "RocketYard|Combat")
	bool IsGettingUp() const { return bGettingUp; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	float GetHealthPercent() const { return MaxHealth > 0.f ? FMath::Clamp(CurrentHealth / MaxHealth, 0.f, 1.f) : 1.f; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	float GetStaminaPercent() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	bool IsStaminaExhausted() const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Vitals")
	void ApplyHealthDamage(float Amount);

	/** Local player only: game time of the last hard landing (thud and jolt played), F2-07 */
	double GetLastHardLandingTime() const { return LastHardLandingTime; }

	/** Test/diagnostics: hard landings this player felt (local player only) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	int32 GetHardLandingCount() const { return HardLandingCount; }

	/** Test/diagnostics: the landing thud is playing on this player's audio device right now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	bool IsHardLandingSoundPlaying() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Admin")
	EAdminGameMode GetAdminGameMode() const { return AdminGameMode; }

	/** True when the cheat was toggled on, or comes with the current admin game mode */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Admin")
	bool HasAdminCheat(EAdminCheat Cheat) const { return IsAdminCheatToggled(Cheat) || IsAdminCheatFromMode(Cheat); }

	bool IsAdminCheatToggled(EAdminCheat Cheat) const { return (AdminCheatFlags & (1 << static_cast<uint8>(Cheat))) != 0; }
	bool IsAdminCheatFromMode(EAdminCheat Cheat) const;
	bool IsAdminFlying() const { return AdminGameMode != EAdminGameMode::Normal; }
	bool IsAdminSpectating() const { return AdminGameMode == EAdminGameMode::Spectator; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	void AdminSetGameMode(EAdminGameMode NewMode);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	void AdminSetCheat(EAdminCheat Cheat, bool bEnable);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	void AdminRefillVitals();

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

	/** 4-digit inmate number on the chest card (0 until the server has given one) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	int32 GetPrisonerNumber() const { return PrisonerNumber; }

#if WITH_EDITOR
	/** Smoke test hook (Tools/Tests/smoke_test_2p.py): same path as pressing / releasing the sprint key. Editor only. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_SetSprintKey(bool bPressed);
#endif

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	/** The inmate number, printed on the white card on the chest */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UTextRenderComponent> ChestCardText;

	UPROPERTY(ReplicatedUsing = OnRep_PrisonerNumber, BlueprintReadOnly, Category = "RocketYard|Player")
	int32 PrisonerNumber = 0;

	UFUNCTION()
	void OnRep_PrisonerNumber();

	/** Puts the number on the card and pins the text to the chest bone */
	void RefreshChestCard();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<USpringArmComponent> ThirdPersonBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<UCameraComponent> ThirdPersonCamera;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Camera")
	bool bIsThirdPerson = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerStash> StashComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_Stamina> StaminaComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<USceneComponent> CarryAttachPoint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> EquippedToolMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> ToolReelMesh;

	/** Owner-only right arm that grips the held tool in first person */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> FirstPersonArmMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Shaft;

	/** Same arm with a bent wrist, so the flashlight points along the forearm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Flashlight;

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
	/** True when the tool sits in the body's hand (other players and 3rd person), false for the owner's 1st-person view */
	bool ShouldShowToolOnBody() const;
	void UpdateFirstPersonArm();
	bool bToolOnBody = false;
	void TriggerToolSwing();
	void UpdateToolSwing(float DeltaSeconds);

	float ToolSwingTimer = 0.f;
	float ToolFlipTimer = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	float ServerSwingCooldown = 0.24f;

	double LastServerSwingTime = -10.0;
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

	/** Last part of the stun: the body gets back on its feet, control returns when it stands */
	UPROPERTY(Replicated)
	bool bGettingUp = false;

	UPROPERTY(Replicated)
	bool bHandsUp = false;

	/** Server: what happens when the current stun ends */
	bool bArrestPending = false;
	bool bFaintPending = false;

	/** Where the knocked-down body is in fall -> lie -> get up */
	uint8 KnockdownPose = 0;
	float KnockdownPoseTimer = 0.f;

	void StartKnockdown(float DurationSeconds);
	void FinishKnockdown();
	void Faint();
	void WakeUpInDorm();
	bool UpdateKnockdownAnimation(float DeltaSeconds);
	void PlayOneShot(UAnimSequence* Anim, float Seconds);
	USceneComponent* GetCatchParent() const;

	double NextShoveTime = 0.0;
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

	/** Landing faster than this (cm/s, about a 7 m drop) costs health. F2-07 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float FallDamageMinSpeed = 1200.f;

	/** Landing this fast (about a 46 m drop) takes all of MaxHealth; in between it scales */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float FallDamageLethalSpeed = 3000.f;

	/** Landing faster than this (about a 4 m drop) gives the landing thud and camera jolt */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float HardLandingSpeed = 900.f;

	UPROPERTY(Transient)
	TObjectPtr<class USoundBase> HardLandingSound;

	TWeakObjectPtr<class UAudioComponent> LastHardLandingAudio;
	double LastHardLandingTime = -100.0;
	int32 HardLandingCount = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Vitals")
	float CurrentStamina = 100.f;

	float TimeSinceLastDamage = 999.f;

	UPROPERTY(ReplicatedUsing = OnRep_AdminState, BlueprintReadOnly, Category = "RocketYard|Admin")
	EAdminGameMode AdminGameMode = EAdminGameMode::Normal;

	UPROPERTY(ReplicatedUsing = OnRep_AdminState, BlueprintReadOnly, Category = "RocketYard|Admin")
	uint8 AdminCheatFlags = 0;

	UFUNCTION()
	void OnRep_AdminState();

	/** Where the player entered spectator mode; used when they leave it inside a wall or under the map */
	FVector SpectatorReturnLocation = FVector::ZeroVector;

	void ApplyAdminState();
	void PlaceAfterSpectating();
	/** Walking, or flying while an admin game mode asks for it */
	void RestoreMovementMode();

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

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ToolSwingAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> HandsUpAnim;

	/** Fall, Loop, GetUp */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<TObjectPtr<UAnimSequence>> TasedAnims;

	/** Idle, Walk, Run, Jump with the right hand gripping an upright shaft (pickaxe, hoe, rod) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<TObjectPtr<UAnimSequence>> ToolHoldAnims;

	/** Idle, Walk, Run, Jump with the right hand pointing the flashlight forward */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<TObjectPtr<UAnimSequence>> FlashlightHoldAnims;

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
