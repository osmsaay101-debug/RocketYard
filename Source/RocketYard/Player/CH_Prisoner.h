#pragma once

#include "CoreMinimal.h"
#include "Core/AdminTypes.h"
#include "Core/RYAvatarTypes.h"
#include "GameFramework/Character.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_ProximityVoice.h"
#include "CH_Prisoner.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UCOMP_PrisonerStash;
class UCOMP_Stamina;
class UCOMP_Footsteps;
class UCOMP_ChainSaw;
class UCOMP_FishingNet;
class UCOMP_PowerTool;
class UCOMP_Smoking;
class UCOMP_SeaJunk;
class UCOMP_Sports;
class UCOMP_SoilVacuum;
class URYTactileComponent;
class UCOMP_PrisonerWatch;
class USceneComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UTextRenderComponent;
class USpotLightComponent;
class USoundAttenuation;
class UVOIPTalker;
class UInputMappingContext;
class UInputAction;
struct FKey;
class UAnimSequence;
class ACaughtSeaActor;
class AFishingBobber;
struct FInputActionValue;

/** F5-05: how a seated prisoner sits */
UENUM(BlueprintType)
enum class ERYSeatPose : uint8
{
	None,
	Rocket,
	Boat,
	/** G-21: a stool (the arm wrestle table): plays the clip that leans over it (G-32) */
	Stool,
	/** G-45: stands (the brakeman's step of the mine cart): held in place, the ordinary standing animation */
	Stand,
	/** G-47: on the toilet chair of a dorm cell / on his back on the prison bed */
	Toilet,
	Bed,
	/** G-08: on a stool of the card table, his cards in the left hand */
	Cards,
	/** G-100: leaning back on a ship's sofa / on a bar stool */
	Sofa,
	BarStool,
	/** G-102: at the tuktuk's steering wheel / beside the driver, a hand on the front post / behind, both hands on the bar in front */
	Drive,
	RideFront,
	RideBack,
	/** G-109: on a stool of the okey table, both hands at his rack */
	Okey,
	/** G-124: hangs from the pull-up bar / leans on the parallel bars / lies under the barbell */
	GymPullUp,
	GymDips,
	GymBench,
	/** G-361: walks on a rolling log, the arms out */
	LogWalk
};

/** F5-05: the seat a prisoner is attached to (replicated so every machine attaches and poses him the same) */
USTRUCT(BlueprintType)
struct FRYSeatState
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Seat")
	TObjectPtr<USceneComponent> Seat;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Seat")
	ERYSeatPose Pose = ERYSeatPose::None;

	/** G-110: where the body was at the end of the frame in which it got up, and what pushes it on from there. The machine of a guest
	 *  puts him there at once: he would get up inside the seat otherwise, and wait there for a correction */
	UPROPERTY()
	FVector_NetQuantize10 StoodAt = FVector::ZeroVector;
	UPROPERTY()
	FVector_NetQuantize10 StoodPush = FVector::ZeroVector;
	/** How often this body got up */
	UPROPERTY()
	uint8 Stood = 0;
};

UCLASS()
class ROCKETYARD_API ACH_Prisoner : public ACharacter
{
	GENERATED_BODY()

public:
	ACH_Prisoner(const FObjectInitializer& ObjectInitializer);

	virtual void BeginPlay() override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void UnPossessed() override;
	virtual void OnRep_PlayerState() override;
	virtual void PawnClientRestart() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void Jump() override;
	virtual bool CanJumpInternal_Implementation() const override;
	virtual void OnJumped_Implementation() override;
	virtual void FellOutOfWorld(const class UDamageType& DamageType) override;
	/** G-21: a move somewhere else (solitary, the dorm, a portal) takes a seated prisoner off his seat first */
	virtual bool TeleportTo(const FVector& DestLocation, const FRotator& DestRotation, bool bIsATest = false, bool bNoCheck = false) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void OnMovementModeChanged(EMovementMode PrevMovementMode, uint8 PreviousCustomMode = 0) override;
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreReplication(IRepChangedPropertyTracker& ChangedPropertyTracker) override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerStash* GetStashComponent() const { return StashComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_Stamina* GetStaminaComponent() const { return StaminaComponent; }

	/** F3-08: tools, carrying, the use key and proximity voice live in their own components; their RPCs are there */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerTools* GetToolsComponent() const { return ToolsComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_SoilVacuum* GetSoilVacuum() const { return VacuumComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_ChainSaw* GetChainSaw() const { return SawComponent; }

	/** G-87 */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_FishingNet* GetFishingNet() const { return NetComponent; }

	/** The machine with a motor in this tool slot (G-83, G-84); null for every other slot */
	UCOMP_PowerTool* GetPowerTool(int32 ToolSlot) const;

	/** G-126 */
	UCOMP_Smoking* GetSmokingComponent() const { return SmokingComponent; }
	/** G-165: underpants on the face, a ring round the belly... */
	UCOMP_SeaJunk* GetSeaJunk() const { return JunkComponent; }
	UCOMP_Sports* GetSports() const { return SportsComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerCarry* GetCarryComponent() const { return CarryComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerInteraction* GetInteractionComponent() const { return InteractionComponent; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_ProximityVoice* GetVoiceComponent() const { return VoiceComponent; }

	/** G-15: hands-on work at a station (rocket bolts, a cell lock, a pan...) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	URYTactileComponent* GetTactileComponent() const { return TactileComponent; }

	/** G-155: whether a guard sees him, how loud it is round him */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerWatch* GetWatchComponent() const { return WatchComponent; }

	// Shortcuts kept for the HUD, work stations and anim graph (forward to the components)
	static constexpr int32 MaxToolLevel = UCOMP_PrisonerTools::MaxToolLevel;
	static int32 GetUpgradePrice(int32 CurrentLevel) { return UCOMP_PrisonerTools::GetUpgradePrice(CurrentLevel); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tools")
	int32 GetEquippedToolSlot() const { return ToolsComponent->GetEquippedToolSlot(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	int32 GetToolLevel(int32 ToolIndex) const { return ToolsComponent->GetToolLevel(ToolIndex); }
	bool CanAffordToolUpgrade(int32 ToolIndex) const { return ToolsComponent->CanAffordToolUpgrade(ToolIndex); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetPickAxePowerMultiplier() const { return ToolsComponent->GetPickAxePowerMultiplier(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Upgrades")
	float GetFlashlightRangeMultiplier() const { return ToolsComponent->GetFlashlightRangeMultiplier(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tools")
	bool IsFlashlightOn() const { return ToolsComponent ? ToolsComponent->IsFlashlightLit() : false; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	AFishingBobber* GetActiveFishingBobber() const { return ToolsComponent->GetActiveFishingBobber(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing")
	ACaughtSeaActor* GetHeldFloppingFish() const { return ToolsComponent->GetHeldFloppingFish(); }
	FVector GetFishingRodTipWorldLocation() const { return ToolsComponent->GetFishingRodTipWorldLocation(); }
	void ClearActiveBobber(AFishingBobber* Bobber) { ToolsComponent->ClearActiveBobber(Bobber); }
	void PickupFloppingFish(ACaughtSeaActor* Fish) { ToolsComponent->PickupFloppingFish(Fish); }
	void AttachCatchMeshToView(ACaughtSeaActor* Fish) { ToolsComponent->AttachCatchMeshToView(Fish); }
	void ClearHeldFloppingFish(ACaughtSeaActor* Fish) { ToolsComponent->ClearHeldFloppingFish(Fish); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Carry")
	AActor* GetCarriedActor() const { return CarryComponent->GetCarriedActor(); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Interaction")
	void GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const { InteractionComponent->GetInteractionTrace(OutStart, OutEnd); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	bool IsOpenMicEnabled() const { return VoiceComponent->IsOpenMicEnabled(); }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Voice")
	void SetOpenMicEnabled(bool bEnableOpenMic) { VoiceComponent->SetOpenMicEnabled(bEnableOpenMic); }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	bool IsVoiceTransmitting() const { return VoiceComponent->IsVoiceTransmitting(); }

	/** Syncs the legacy BlueprintReadOnly CurrentStamina mirror from UCOMP_Stamina (used by HUD & 2P smoke test). */
	void SyncStaminaMirror(float NewCurrentStamina, bool bNewExhausted);
	void SetMoveSpeed(bool bSprinting);

	/** Server: hands behind the head while a guard searches this prisoner */
	void SetHandsUp(bool bNewHandsUp) { bHandsUp = bNewHandsUp; }
	bool IsHandsUp() const { return bHandsUp; }

	/** F5-05 server: sits the prisoner in Seat. The body is attached to the seat (it moves with whatever the seat is on),
	 *  walking is off and the sitting pose plays. The capsule's bottom goes to the seat's origin, facing its +X.
	 *  G-99: nothing happens when somebody else is in it: check GetSeat() afterwards. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Seat")
	void SitInSeat(USceneComponent* Seat, ERYSeatPose Pose);

	/** F5-05 server: stands up from the seat */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Seat")
	void LeaveSeat();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Seat")
	bool IsSeated() const { return IsValid(SeatState.Seat); }

	/** G-110, server: where a sitting guest looks, turned from his seat (he sends no moves from there that would say it) */
	void SetSeatLook(const FRotator& FromSeat);
	USceneComponent* GetSeat() const { return IsValid(SeatState.Seat) ? SeatState.Seat.Get() : nullptr; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Seat")
	ERYSeatPose GetSeatPose() const { return IsValid(SeatState.Seat) ? SeatState.Pose : ERYSeatPose::None; }

	/** Server: a guard takes this prisoner to solitary as soon as the stun is over */
	void ArrestAfterStun() { bArrestPending = bIsTased; }
	bool IsArrestPending() const { return bArrestPending; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Camera")
	void ToggleCameraPerspective();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Camera")
	bool IsThirdPerson() const { return bIsThirdPerson; }

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Combat")
	void ApplyTaserStun(float DurationSeconds = 3.5f);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Combat")
	bool IsTased() const { return bIsTased; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Combat")
	bool IsGettingUp() const { return bGettingUp; }
	bool IsFlung() const { return bFlung; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	float GetStaminaPercent() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Vitals")
	bool IsStaminaExhausted() const;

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

	/** G-50: the material of this prisoner's first-person arms; null: the mesh's own */
	class UMaterialInterface* GetArmMaterial() const;

	/** G-161: his looks. Server: puts them on for everybody */
	void SetAvatar(const FRYAvatar& Look);
	const FRYAvatar& GetAvatar() const { return Avatar; }
	class UCOMP_Avatar* GetAvatarComponent() const { return AvatarComponent; }
	/** The headlamp goes where it belongs on this head and hat */
	void WearHeadlampOf(const class UCOMP_Avatar& Worn);

	/** G-55: the hands of the own first-person view (they do nothing on other machines) */
	class URYFirstPersonHands* GetFirstPersonHands() const { return FirstPersonHands; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Settings")
	bool GetInvertMouseY() const { return bInvertMouseY; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Settings")
	void SetInvertMouseY(bool bInvert);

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

	/** G-50: row Prisoner_<LookIndex+1> of DT_CharacterLooks; the server picks it (AGM_PrisonIsland::GetPrisonerLook) */
	UPROPERTY(ReplicatedUsing = OnRep_LookIndex, BlueprintReadOnly, Category = "RocketYard|Player")
	int32 LookIndex = INDEX_NONE;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<class UDataTable> LooksTable;

	UFUNCTION()
	void OnRep_LookIndex();

	/** G-161: what he looks like, picked by himself in the main menu or, without that, the row Prisoner_<LookIndex+1> of DT_AvatarPresets */
	UPROPERTY(ReplicatedUsing = OnRep_Avatar)
	FRYAvatar Avatar;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Player")
	TObjectPtr<class UCOMP_Avatar> AvatarComponent;

	UFUNCTION()
	void OnRep_Avatar();

	/** The clothes have changed: number card and headlamp go to their new places */
	void OnAvatarDressed();

	/** The headlamp in the body's rest pose, away from its place on the first prisoner's head */
	void PlaceHeadlamp(const FVector& Shift, float Scale);

	/** Body, first-person sleeve, headlamp and chest card of the look; without one the constructor's prisoner stays */
	void ApplyLook();
	const struct FRYCharacterLookRow* GetLook() const;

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

	/** F3-10: footstep sounds from the walk cycle's foot plants */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_Footsteps> FootstepsComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerTools> ToolsComponent;

	/** G-83 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_SoilVacuum> VacuumComponent;

	/** G-84 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_ChainSaw> SawComponent;

	/** G-87 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_FishingNet> NetComponent;

	/** G-126: the pack in his pocket and the cigarette in his hand */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_Smoking> SmokingComponent;

	/** G-165: what he wears of the junk from the fishing hook */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_SeaJunk> JunkComponent;

	/** G-179: matches, lay-ups, dunks */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_Sports> SportsComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerCarry> CarryComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerInteraction> InteractionComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_ProximityVoice> VoiceComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<URYTactileComponent> TactileComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerWatch> WatchComponent;

	// The components work on this prisoner's meshes, camera and state
	friend class UCOMP_PrisonerTools;
	friend class UCOMP_PowerTool;
	friend class UCOMP_SoilVacuum;
	friend class UCOMP_ChainSaw;
	friend class UCOMP_FishingNet;
	friend class UCOMP_Smoking;
	friend class UCOMP_SeaJunk; // G-165: thrown over (StartKnockdown)
	friend class UCOMP_Sports;
	friend class AFishingNet;
	friend class UCOMP_PrisonerCarry;
	friend class UCOMP_PrisonerInteraction;
	friend class UCOMP_ProximityVoice;
	friend class ASeatedGameTable; // G-08, G-109: a seated player puts a card or a tile down (PlayOneShot)
	friend class AClubStage; // G-100: the glass in his hand, a sip (PlayOneShot)
	friend class AClubRing; // G-363: knocked down and up again (StartKnockdown), punches (PlayOneShot)
	friend class ADormCanteen; // G-115: a sip, a puff (PlayOneShot)
	friend class ASeaShark; // G-164: its tail knocks him down (StartKnockdown)
	friend class AOpenSeaShark; // G-169: takes his eyes into its mouth, and he wakes up in the dorm (WakeUpInDorm)
	friend class URYIslandSafety; // G-169: below the island again and again (WakeUpInDorm)

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<USceneComponent> CarryAttachPoint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> EquippedToolMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> ToolReelMesh;

	/** G-86: a better rod's further hooks, on the line along the rod */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<class UInstancedStaticMeshComponent> ToolHooksMesh;

	/** G-55: the living hands of the own view; the static arm below is only the stand-in while their mesh is missing */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<class URYFirstPersonHands> FirstPersonHands;

	/** Owner-only right arm that grips the held tool in first person */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> FirstPersonArmMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<USpotLightComponent> FlashlightBeam;

	/** Hands-free headlamp worn on the prisoner's forehead (visible in 3rd-person and to co-op teammates). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMeshComponent> HeadlampMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Voice")
	TObjectPtr<UVOIPTalker> ProximityVOIPTalker;

	UPROPERTY(ReplicatedUsing = OnRep_IsTased, BlueprintReadOnly, Category = "RocketYard|Combat")
	bool bIsTased = false;

	UFUNCTION()
	void OnRep_IsTased();

	/** Last part of the stun: the body gets back on its feet, control returns when it stands */
	UPROPERTY(Replicated)
	bool bGettingUp = false;

	/** G-165: thrown over by soap or a mine, not tased: the fall does not stop him in the air */
	UPROPERTY(Replicated)
	bool bFlung = false;

	UPROPERTY(Replicated)
	bool bHandsUp = false;

	/** F5-05 */
	UPROPERTY(ReplicatedUsing = OnRep_SeatState, BlueprintReadOnly, Category = "RocketYard|Seat")
	FRYSeatState SeatState;

	UFUNCTION()
	void OnRep_SeatState();

	/** Attaches to / detaches from SeatState.Seat on this machine */
	void ApplySeatState();

	/** G-21: this machine has set the body up for a seat (no collision, no movement tick) and owes the teardown; decided
	 *  from SeatState alone, so a replicated attachment arriving first or a seat that is destroyed first never skips it */
	bool bSeatApplied = false;

	/** G-110, server: he got up in this frame; where that put him is read when the frame is sent */
	bool bStoodNow = false;
	/** G-110, guest: he sat on this machine, and the count of the last time he got up here */
	bool bSatHere = false;
	/** G-249: the seat he is on switched his view to the one from outside; it goes back when he gets up */
	bool bSeatTurnedView = false;
	uint8 SeenStood = 0;
	/** G-110: the view from the seat: on the server as the guest told it, on his machine as he told it last */
	void TickSeatLook();
	FRotator SeatLook = FRotator::ZeroRotator;
	bool bSeatLook = false;
	/** G-124: his eyes go up and down with the exercise; what is left of the way there from where they were */
	FVector GymEyeOff = FVector::ZeroVector;
	bool bGymEye = false;
	double NextSeatLook = 0.0;
	double SeatLookAgain = 0.0;

	/** G-47: the first-person camera sits at the eye of a dorm bed / toilet now */
	bool bDormEye = false;
	/** G-21: the body's pose ticks on its own while seated (a remote client sends no moves from a seat, and the server's
	 *  copy of its body would otherwise freeze in the last pose); the mesh's own setting comes back on getting up */
	bool bSeatSavedAutonomousTickPose = false;

	/** Server: what happens when the current stun ends */
	bool bArrestPending = false;

	void StartKnockdown(float DurationSeconds);
	void FinishKnockdown();
	void WakeUpInDorm();
	/** One-shot over the upper body (ABP_Prisoner's UpperBody slot); the legs keep walking. */
	void PlayOneShot(UAnimSequence* Anim, float PlayRate = 1.f);

	float TaseStunTimer = 0.f;
	float TaseCameraAlpha = 0.f;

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

	/** G-83: the soil vacuum */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot5Action;

	/** G-84: the chainsaw */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot6Action;

	/** G-87: the throw net */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolSlot8Action;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ToolHolsterAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> FlashlightToggleAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> PrimaryUseAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float WalkSpeed = 340.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float SprintSpeed = 640.f;

	/** F3-09: steering while in the air (0 = none, 1 = full) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float AirControlAmount = 0.35f;

	/** F3-09: a jump still works this long after walking off an edge */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement", meta = (ClampMin = "0.0", ClampMax = "0.5"))
	float CoyoteTime = 0.1f;

	/** F3-09: take-off speed; 470 cm/s with normal gravity lifts the feet 113 cm: crates and beds yes, barrels and fences no (docs/tasarim/ziplama.md) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float JumpVelocity = 470.f;

	/** F3-09: capsule half height while crouching (standing is 88) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float CrouchedHalfHeight = 55.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Movement")
	float CrouchSpeed = 170.f;

	/** World time this prisoner walked off an edge without jumping (coyote time), or a large negative number */
	double LeftGroundTime = -100.0;

	/** G-174: when he was told last that he is too tired to jump */
	double LastTiredHint = -100.0;

	/** Eye height smoothing: the capsule snaps when crouching, the camera follows over a few frames */
	float CrouchCameraLag = 0.f;

	/** Landing this fast (about a 46 m drop) thuds and jolts the most */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Vitals")
	float HardestLandingSpeed = 3000.f;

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
	TObjectPtr<UInputAction> CrouchAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> InventoryToggleAction;

	void EnsureFallbackInputSetup();
	void ApplyDefaultInputMappingContext();
	void HandleMove(const FInputActionValue& Value);
	void HandleLook(const FInputActionValue& Value);
	/** G-139: at a game table the wheel goes from card to card */
	void HandleWheelUp();
	void HandleWheelDown();
	/** G-168: [R] and [X] mean something at a game table only */
	void HandleStationKey(FKey Key);
	void HandleToggleCamera();
	void HandleSprintStart();
	void HandleSprintStop();
	void HandleCrouchStart();
	void HandleCrouchStop();
	void UpdateCrouchCamera(float DeltaSeconds);
	/** The eyes stood out of their place in the last frame */
	bool bEyesLeant = false;
	void HandleToggleInventory();
	void HandleTogglePauseMenu();
	/** G-291: the first steps on the screen, away or back */
	void HandleGuideKey();

	float MouseSensitivity = 1.0f;
	bool bInvertMouseY = false;
	void ApplyCameraPerspective();
};
