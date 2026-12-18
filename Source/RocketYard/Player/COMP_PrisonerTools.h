#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Tactile/RYTactileStation.h"
#include "COMP_PrisonerTools.generated.h"

class ACH_Prisoner;
class ACaughtSeaActor;
class AFishingBobber;
class UAnimSequence;
class UStaticMesh;

/**
 * F3-08: the prisoner's tools - equip slots, swing hits, pick/axe flip, flashlight, fishing and tool upgrades.
 * The meshes it moves (held tool, reel, first-person arm, flashlight beam) stay components of ACH_Prisoner.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerTools : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerTools();

	static constexpr int32 MaxToolLevel = 5;
	/** F7-11: 3000 before; with the night exposure limit (Map_Island_Main post process) 3000 turned what it lit white */
	/** G-01: 1200 still washed the sea and the pier white at night; the level now grows the reach, the brightness only a little */
	static constexpr float FlashlightLumens = 500.f;
	static constexpr float FlashlightLumensPerLevel = 0.1f;
	static constexpr float FlashlightRadius = 1800.f;
	/** F7-11: other prisoners' beams are drawn this much dimmer on each screen, so eight beams on one spot do not wash it out */
	static constexpr float OtherPlayersFlashlightScale = 0.35f;

	virtual void BeginPlay() override;

	/** Called by URYAnimNotify_ToolContact when the swing clip reaches the blow */
	void OnToolContactNotify();
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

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

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Upgrades")
	void Server_UpgradeTool(int32 ToolIndex);

	/** F5-06 corn harvest ("follow the order"): the client only says which mouse button it pressed; the server holds
	 *  the order, the time limit and the result. */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Farming")
	void Server_HarvestClick(bool bRightButton);

	/** Server: starts the click order for this ripe cob (from the cob's [E]) */
	bool BeginCornHarvest(class ACornStalkHarvestActor* Stalk);
	/** Server: ends the harvest; the cob gives corn on success, is ruined on failure */
	void EndCornHarvest(bool bSuccess, const FString& FailReason);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	bool IsHarvesting() const { return HarvestStalk != nullptr; }
	bool HarvestStalkIs(const AActor* Stalk) const { return Stalk && HarvestStalk == Stalk; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	int32 GetHarvestStep() const { return HarvestStep; }

	/** 0 = left button, 1 = right button */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	TArray<uint8> GetHarvestSequence() const { return HarvestSequence; }

	/** HUD text for the order: done steps, the next one in brackets */
	FText GetHarvestLabel() const;

	/** G-18, owning client: what the mini-game HUD shows for a tool job that runs without a tactile station
	 *  (fishing, mining an ore node, chopping a tree). Reads replicated / local state only. False: no tool job. */
	bool GetToolHudState(FRYTactileHudState& Out) const;

	/** G-18 (owning client): one of this prisoner's tool blows landed on Target (an ore node or a tree); Kind and Streak
	 *  as the target's hit FX tells them. Cosmetic only: the HUD reads it, nothing is decided from it. */
	void NoteLocalToolHit(AActor* Target, uint8 Kind, uint8 Streak);

	/** Steps in one cob's order */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 HarvestSequenceLength = 4;

	/** Seconds to finish the order before the cob dries out (server clock) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float HarvestTimeLimit = 6.f;

	/** Clicks closer together than this are dropped (spam guard) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float HarvestClickMinInterval = 0.08f;

	/** Tool swing over the upper body on every machine (the legs keep walking). */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayToolSwing(bool bDig);

	/** G-15: the first-person swing of the held tool only (a tactile station judges the blow itself) */
	void PlayTactileSwing() { TriggerToolSwing(); }

	/** G-05: the pickaxe with its spike forward digs (mine rock, ore, cave walls); everything else swings */
	bool IsDigSwing() const { return EquippedToolSlot == 1 && !bPickAxeInAxeMode; }

	// Input (owning client)
	void HandleEquipSlot1();
	void HandleEquipSlot2();
	void HandleEquipSlot3();
	void HandleEquipSlot4();
	void HandleHolster();
	void HandleToggleFlashlight();
	void HandlePrimaryUse();
	void HandlePrimaryUseRelease();
	void HandleFlipTool();
	/** F5-06: right mouse button (only used by the corn harvest order for now) */
	void HandleSecondaryUse();
	void HandleSecondaryUseRelease();

	void PickupFloppingFish(ACaughtSeaActor* Fish);
	void AttachCatchMeshToView(ACaughtSeaActor* Fish);
	void ClearHeldFloppingFish(ACaughtSeaActor* Fish);
	void ClearActiveBobber(AFishingBobber* Bobber);
	/** Removes the line in the water (knocked down, tool put away). */
	void DestroyActiveBobber();
	FVector GetFishingRodTipWorldLocation() const;
	void RefreshEquippedToolVisuals();

	int32 GetEquippedToolSlot() const { return EquippedToolSlot; }
	bool IsPickAxeInAxeMode() const { return bPickAxeInAxeMode; }
	AFishingBobber* GetActiveFishingBobber() const { return ActiveFishingBobber.Get(); }
	ACaughtSeaActor* GetHeldFloppingFish() const { return HeldFloppingFish.Get(); }

	int32 GetToolLevel(int32 ToolIndex) const;
	static void GetUpgradeCostForNextLevel(int32 CurrentLevel, int32& OutWood, int32& OutMetal, int32& OutCash);
	bool CanAffordToolUpgrade(int32 ToolIndex, int32& OutHaveWood, int32& OutHaveMetal, int32& OutHaveCash) const;
	UStaticMesh* GetToolPreviewMesh(int32 ToolIndex, UStaticMesh*& OutOptionalReelMesh) const;
	float GetPickAxePowerMultiplier() const { return 1.0f + (GetToolLevel(0) - 1) * 0.30f; }
	float GetHoeYieldBonusChance() const { return (GetToolLevel(1) - 1) * 0.15f; }
	float GetFishingSweetSpotBonus() const { return (GetToolLevel(2) - 1) * 0.04f; }
	float GetFlashlightRangeMultiplier() const { return 1.0f + (GetToolLevel(3) - 1) * 0.35f; }
	/** G-01: the beam's lumens on this screen: a little more per level, and other prisoners' beams dimmer (F7-11) */
	float GetFlashlightLumens(bool bOwnBeam) const
	{
		return FlashlightLumens * (1.0f + (GetToolLevel(3) - 1) * FlashlightLumensPerLevel) * (bOwnBeam ? 1.f : OtherPlayersFlashlightScale);
	}

protected:
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Shaft;

	/** First-person forearm for the flashlight (held differently). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Flashlight;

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

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ToolSwingAnim;

	/** G-05: both hands drive the pick down into the ground (Anim_Prisoner_V3_Dig, its own ToolContact notify) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> DigSwingAnim;

	/** G-05: play rate of the dig clip, so its blow lands at SwingContactTime like the swing's (mining pace unchanged) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Animation")
	float DigClipRate = 1.f;

	/** G-05: the last body swing on this machine was the dig clip */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Animation")
	bool bLastSwingWasDig = false;

	UPROPERTY(ReplicatedUsing = OnRep_EquippedTool, BlueprintReadOnly, Category = "RocketYard|Tools")
	int32 EquippedToolSlot = 1;

	UPROPERTY(ReplicatedUsing = OnRep_FlashlightOn, BlueprintReadOnly, Category = "RocketYard|Tools")
	bool bFlashlightOn = false;

	/** G-01: the flashlight's own switch (server only). The beam (bFlashlightOn) burns only while the flashlight is in
	 *  the hand and this is on, so putting the flashlight away and taking it out again keeps what the player chose. */
	bool bFlashlightSwitchOn = true;
	/** G-01: server time of the last T press that counted (one toggle per FlashlightToggleCooldown) */
	double LastFlashlightToggleTime = -1.0;
	// G-15 fishing RPC guards (server clock): one cast per 0.4 s, reel taps and held changes on a budget, slaps 0.2 s apart
	double LastCastTime = -1.0;
	double LastReelTapTime = -1.0;
	double LastSlapTime = -1.0;
	float ReelHeldBudget = 8.f;
	double LastReelHeldTime = 0.0;
	static constexpr double FlashlightToggleCooldown = 0.2;

	/** true = axe blade forward (trees), false = pick spike forward (mine) */
	UPROPERTY(ReplicatedUsing = OnRep_PickAxeMode, BlueprintReadOnly, Category = "RocketYard|Tools")
	bool bPickAxeInAxeMode = true;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<AFishingBobber> ActiveFishingBobber;

	UPROPERTY(ReplicatedUsing = OnRep_HeldFloppingFish, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACaughtSeaActor> HeldFloppingFish;

	/** Upgrade level (1..MaxToolLevel) of PickAxe, Hoe, FishingRod, Flashlight */
	/** F5-06: the cob being harvested and its click order (owner only) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<AActor> HarvestStalk;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	TArray<uint8> HarvestSequence;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 HarvestStep = 0;

	double HarvestStartTime = 0.0;
	double LastHarvestClickTime = -1.0;

	UPROPERTY(ReplicatedUsing = OnRep_ToolLevels, BlueprintReadOnly, Category = "RocketYard|Upgrades")
	TArray<int32> ToolLevels;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	float ServerSwingCooldown = 0.24f;

	/** F3-10: seconds from the start of the swing clip to the blow, read from its ToolContact notify */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tools")
	float SwingContactTime = 0.233f;

	/** F3-10: world time (on this machine) the body swing started and the tool-contact notify fired */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tools")
	float LastSwingAnimTime = -1.f;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tools")
	float LastContactNotifyTime = -1.f;

	/** G-15 (this machine): hit-stops felt when the pick bit into the mine shaft rock */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tools")
	int32 LocalShaftHitStops = 0;


	UFUNCTION()
	void OnRep_EquippedTool();

	UFUNCTION()
	void OnRep_FlashlightOn();

	UFUNCTION()
	void OnRep_PickAxeMode();

	UFUNCTION()
	void OnRep_HeldFloppingFish();

	UFUNCTION()
	void OnRep_ToolLevels();

private:
	ACH_Prisoner* Prisoner() const;
	void ApplyToolLevelEffects();
	bool ShouldShowToolOnBody() const;
	USceneComponent* GetCatchParent() const;
	void UpdateFirstPersonArm();
	void TriggerToolSwing();
	void UpdateToolSwing(float DeltaSeconds);
	/** Server: the swing's trace and its effect on what it hits, run when the blow lands */
	void ResolveSwingHit();

	/** Server: world times at which accepted swings land */
	TArray<double> PendingSwingHits;

	bool bToolOnBody = false;
	float ToolSwingTimer = 0.f;
	static constexpr float FirstPersonSwingRecovery = 0.1f;
	float ToolFlipTimer = 0.f;
	double LastServerSwingTime = -10.0;
	float FlipStartYaw = -14.f;
	float FlipTargetYaw = -14.f;
	bool bChargingCast = false;
	float CastChargeAlpha = 0.f;
	float ReelSpinAngle = 0.f;
	// G-18 (owning client): the last ore node / tree this prisoner's blow landed on, for the mini-game HUD
	TWeakObjectPtr<AActor> HudToolTarget;
	double HudToolHitTime = -100.0;
	double HudToolPrevHitTime = -100.0;
	uint8 HudToolHitKind = 0;
	uint8 HudToolHitStreak = 0;
	FVector BaseToolRelLoc = FVector(46.f, 22.f, -26.f);
	FRotator BaseToolRelRot = FRotator(12.f, -15.f, 0.f);
};
