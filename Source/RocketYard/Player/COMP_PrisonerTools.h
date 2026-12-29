#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/DataTable.h"
#include "Player/RYFirstPersonHands.h"
#include "Tactile/RYTactileStation.h"
#include "COMP_PrisonerTools.generated.h"

class ABrakeCart;
class ACH_Prisoner;
class ACaughtSeaActor;
class AFishingBobber;
class UAnimSequence;
class URYBentRod;
class USkeletalMesh;
class UStaticMesh;

/** G-77: price of one step of any tool (DT_ToolUpgrades); the row name is the level it leads to: Level2, Level3, Level4. Level1 = what everybody starts with */
USTRUCT(BlueprintType)
struct FToolUpgradeRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Paid with the player's own money */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") int32 Price = 0;
	/** G-72: how much wider than at the first level the pick digs in the mine at this level (cm, in steps of ADailyCave::DigCell) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") float DigWider = 0.f;
	/** G-82: for how many blows of a first-level axe one blow in a tree counts at this axe level */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") float ChopPower = 1.f;
	/** G-116, G-118: so many cobs, so many fish a basket of this level holds */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") int32 BasketCorn = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") int32 BasketFish = 0;
	/** G-92, G-158, the rod: how much more it gives than at the first level: a smaller turn holds the fish, the line takes more (AFishingBobber::RodAt) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") float ReelBandMore = 0.f;
	/** G-92, the rod: how much likelier than at the first level a rare catch is at this level (0..1) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") float RareMore = 0.f;
	/** G-92, the rod: how many times as fast as at the first level the catch comes in at this level */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") float ReelPace = 1.f;
	/** G-86, the rod: how many hooks hang on the line at this level: at most so many fish come with one cast */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") int32 Hooks = 1;
	/** G-238, the belt bag: how many pieces one of its places holds at this level */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Upgrade") int32 BagDepth = 1;
};

/**
 * F3-08: the prisoner's tools - equip slots, swing hits, headlamp, fishing and tool upgrades.
 * The meshes it moves (held tool, reel, first-person arm, flashlight beam) stay components of ACH_Prisoner.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerTools : public UActorComponent
{
	GENERATED_BODY()

public:
	/** The beam is burning right now (G-41: creatures react to it) */
	bool IsFlashlightLit() const { return bFlashlightOn; }
	/** G-168, server: works out anew whether the lamp burns: its switch is on, he owns one and no game keeps it dark. The switch stays as he
	 *  left it, so the lamp comes back however the game ends. URYTactileComponent calls this whenever a session begins or ends */
	void ServerRefreshLamp();
	/** G-168, server: a game without a session (the wheel of fortune) keeps the lamp dark for so many seconds; 0: no longer */
	void ServerDarkenLampFor(float Seconds);
	/** G-168, server: a game keeps the lamp dark now (IRYTactileStation::TactileDarkensLamp); T is not listened to meanwhile */
	bool IsLampKeptDark() const;

	UCOMP_PrisonerTools();

	/** G-203: three upgrades. The best level is as strong as the fifth was before; a save with a fifth level gets it (RestoreLevels) */
	static constexpr int32 MaxToolLevel = 4;
	/** The models are SM_Tool_..._L1 to L5: the best level has the fifth one */
	static constexpr int32 GetModelNumber(int32 Level) { return Level >= MaxToolLevel ? 5 : Level; }
	/** What has a level of its own (index into ToolLevels). G-91: the first four are the belt's slots 1, 2, 3 and T; the basket is not in the belt. G-238: nor is the belt bag */
	enum : int32 { Pick, Axe, Rod, Lamp, Basket, Bag, NumLevels };
	/** G-91: where the reel (SM_Tool_Reel_L1..5, it turns about its own X axis) sits on the rod */
	static inline const FVector ReelPlace = FVector(-9.0, 0.0, 44.3);
	/** G-69: the headlamp does not fall off with the square of the distance: that made a wall in front of the eyes glaring
	 *  white and the way behind it black, and the picture changed with every step. Near things now get one even light; from
	 *  about 5 m on it is as bright as the 500 lumens of G-01 were. No unit: with this falloff the engine takes the number as it is. */
	static constexpr float FlashlightBrightness = 24.f;
	static constexpr float FlashlightFalloff = 6.f;
	/** G-296: what is close gets less of it, else a wall before the eyes is white: the share of the beam at a distance (cm). Full from FlashlightFullFrom on */
	static constexpr float FlashlightNearShare = 0.10f;
	static constexpr float FlashlightFullFrom = 900.f;
	static float GetFlashlightShare(float Distance) { return FMath::Lerp(FlashlightNearShare, 1.f, FMath::Pow(FMath::Clamp(Distance / FlashlightFullFrom, 0.f, 1.f), 1.2f)); }
	/** G-01: the level grows the reach, the brightness only a little */
	static constexpr float FlashlightBrightnessPerLevel = 0.4f / (MaxToolLevel - 1);
	static constexpr float FlashlightRangePerLevel = 1.4f / (MaxToolLevel - 1);
	static constexpr float FlashlightConePerLevel = 20.f / (MaxToolLevel - 1);
	/** The outer angle of the first level's beam */
	static constexpr float FlashlightCone = 36.f;
	static constexpr float FlashlightRadius = 1800.f;
	/** F7-11: other prisoners' beams are drawn this much dimmer on each screen, so eight beams on one spot do not wash it out */
	static constexpr float OtherPlayersFlashlightScale = 0.35f;

	virtual void BeginPlay() override;

	/** Called by URYAnimNotify_ToolContact when the swing clip reaches the blow */
	void OnToolContactNotify();
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_EquipToolSlot(int32 NewSlot); // 0 = empty hands; 4 is no slot, the headlamp has only its own key (G-111)

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_ToggleFlashlight();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_SwingTool();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_CastFishingLine(float ChargeAlpha);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Tools")
	void Server_ReelFishingLine();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Fishing")
	void Server_SetFishingReelHeld(bool bHeld);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Fishing")
	void Server_SlapHeldFish();
	/** G-181, his own machine: the slap is seen at once, the server counts it */
	void SlapHeldFish();
	USceneComponent* GetCatchParent() const;

	/** G-177: the moment after the wriggling fish left his hands (AfterSlapSeconds): a click that was meant as one more slap does nothing else.
	 *  The server asks it as well (UCOMP_PrisonerInteraction::Server_UseOddity) */
	bool IsSlapLocked() const;

	/** G-91: only at the bench (AToolBench::IsAtBench; G-105: in front of the x-ray building) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Upgrades")
	void Server_UpgradeTool(int32 ToolIndex);

	/** G-18, owning client: what the mini-game HUD shows for a tool job that runs without a tactile station
	 *  (fishing, mining an ore node). Reads replicated / local state only. False: no tool job. */
	bool GetToolHudState(FRYTactileHudState& Out) const;

	/** G-18 (owning client): one of this prisoner's tool blows landed on Target (an ore node); Kind and Streak
	 *  as the target's hit FX tells them. Cosmetic only: the HUD reads it, nothing is decided from it. */
	void NoteLocalToolHit(AActor* Target, uint8 Kind, uint8 Streak);

	/** Tool swing over the upper body on every machine (the legs keep walking). */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayToolSwing(bool bDig);

	/** G-15: the first-person swing of the held tool only (a tactile station judges the blow itself) */
	void PlayTactileSwing() { TriggerToolSwing(); }

	/** G-05: the pickaxe digs (mine rock, ore, cave walls); everything else swings */
	bool IsDigSwing() const { return EquippedToolSlot == Pick + 1; }
	/** G-43: swings follow the body's pace (cave gas) */
	float GetSwingPace() const;

	// Input (owning client)
	void HandleEquipSlot1();
	void HandleEquipSlot2();
	void HandleEquipSlot3();
	/** G-83: the soil vacuum, once he has bought it */
	void HandleEquipSlot5();
	/** G-84: the chainsaw, once he has bought it */
	void HandleEquipSlot6();
	/** G-87: the throw net, once he has bought it */
	void HandleEquipSlot8();
	/** The tool in the hand as it sits in the body's right hand (its bone's space) */
	FTransform GetToolInBodyHand() const;
	void HandleHolster();
	void HandleToggleFlashlight();
	void HandlePrimaryUse();
	void HandlePrimaryUseRelease();
	/** Right mouse button: the second hand at a tactile station */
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
	AFishingBobber* GetActiveFishingBobber() const { return ActiveFishingBobber.Get(); }
	ACaughtSeaActor* GetHeldFloppingFish() const { return HeldFloppingFish.Get(); }

	/** G-150: he owns this tool (Pick, Axe, Rod, Lamp): taken from an AToolStand. The basket and the belt bag always count. Known on every machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Tools")
	bool HasTool(int32 ToolIndex) const;
	/** G-150: where this tool is taken: "Maden girisinde"... */
	static FText GetToolSource(int32 ToolIndex);
	/** G-150: "Kazma", "Balta", "Olta", "Kafa feneri" and its key "[1]", "[2]", "[3]", "[T]" */
	static const TCHAR* GetToolName(int32 ToolIndex);
	static const TCHAR* GetToolKey(int32 ToolIndex);
	/** G-150: true when he owns it; if not he is told where to take it. On the server and on his own machine */
	bool RequireTool(int32 ToolIndex);
	/** G-150, server: the tools of this mask (bit = Pick, Axe, Rod, Lamp) are his from now on */
	static constexpr uint8 AllTools = (1 << Pick) | (1 << Axe) | (1 << Rod) | (1 << Lamp);
	void GiveTools(uint8 Mask);
	/** G-150, server: what he had taken, from a save or from before he left */
	void RestoreTaken(uint8 Mask);
	uint8 GetTakenTools() const { return TakenTools; }
	/** G-150, server: he owns what he has taken and everything no stand of this world hands out. Asked again once the stands are there */
	void RefreshOwnedTools();
	int32 GetToolLevel(int32 ToolIndex) const;
	/** G-77: what the step from this level to the next costs (DT_ToolUpgrades); 0 = there is no next step */
	static int32 GetUpgradePrice(int32 CurrentLevel);
	/** G-72: FToolUpgradeRow::DigWider of this pick level; 0 at the first */
	static float GetDigWider(int32 Level);
	/** G-82: FToolUpgradeRow::ChopPower of this axe level (1 at the first) */
	static float GetChopPower(int32 Level);
	/** G-116, G-118: so many of these goods (ItemId: corn "Hay", or "Fish") go into a basket of this level */
	static int32 GetBasketHolds(FName ItemId, int32 Level);
	/** G-92: FToolUpgradeRow::ReelBandMore, ::RareMore (0 at the first) and ::ReelPace (1 at the first) of this rod level */
	static float GetReelBandMore(int32 Level);
	static float GetRareMore(int32 Level);
	static float GetReelPace(int32 Level);
	/** G-86: FToolUpgradeRow::Hooks of this rod level (1 at the first) */
	static constexpr int32 MostHooks = 6;
	static int32 GetHooks(int32 Level);
	/** G-238: so many pieces one place of the belt bag holds at this level */
	static int32 GetBagDepth(int32 Level);
	/** G-239: everything the bench makes better, the basket and the bag too, as in "Önce kazman son seviye olmalı" */
	static const TCHAR* GetNameOfLeveled(int32 ToolIndex);
	/** SM_Tool_Bag_L1..L4 */
	static UStaticMesh* GetBagMesh(int32 Level);
	/** G-86: the hooks beyond the first (that one is on the rod's own model) hang along the line on the rod: On is a child of the rod */
	static void HangHooksOnRod(class UInstancedStaticMeshComponent* On, int32 Level);
	static UStaticMesh* GetHookMesh();
	/** Server: levels from a save or from before he left */
	void RestoreLevels(const TArray<int32>& Levels, int32 BagLevel = 1);
	const TArray<int32>& GetToolLevels() const { return ToolLevels; }
	/** The player's own money is enough for the next level of this tool */
	bool CanAffordToolUpgrade(int32 ToolIndex) const;
	/** G-91: the model of this tool at this level; the basket has one model and pieces that are put on it */
	static UStaticMesh* GetToolMesh(int32 ToolIndex, int32 Level);
	static UStaticMesh* GetReelMesh(int32 Level);
	float GetPickAxePowerMultiplier() const { return 1.0f + (GetToolLevel(Pick) - 1) * 1.2f / (MaxToolLevel - 1); }
	float GetFlashlightRangeMultiplier() const { return 1.0f + (GetToolLevel(Lamp) - 1) * FlashlightRangePerLevel; }
	/** G-01: the beam's brightness on this screen: a little more per level, and other prisoners' beams dimmer (F7-11) */
	float GetFlashlightBrightness(bool bOwnBeam) const
	{
		return FlashlightBrightness * (1.0f + (GetToolLevel(Lamp) - 1) * FlashlightBrightnessPerLevel) * (bOwnBeam ? 1.f : OtherPlayersFlashlightScale);
	}

	/** G-73: leaning into a mine cart, how far the eyes are from their usual place, in the prisoner's own axes. Called once
	 *  per frame by the prisoner's camera code. The server leans its copy of him as well: [E] is aimed from this camera there. */
	FVector UpdatePushLean(float DeltaSeconds);
	const FVector& GetPushLean() const { return PushLean; }

	/** G-73, pictures in the editor (never in a game): he looks Yaw / Pitch degrees off the cart that ABrakeCart::Debug_Push gave
	 *  him, walking at Speed, for so many seconds. Says where the wrists are and what the view shows. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_PushPicture(float Yaw, float Pitch, float Seconds, float Speed);

	/** G-102, pictures in the editor (never in a game): he sits in the tuktuk already. The body with this look, or (with the arms in Look) his own
	 *  view turned by Yaw / Pitch, after so many seconds. Says how far the fists are from what they hold. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_SeatPicture(USkeletalMesh* Look, float Seconds, bool bOwnView, float Yaw = 0.f, float Pitch = 0.f, FVector EyeOff = FVector::ZeroVector);

	/** G-83, pictures in the editor (never in a game): this tool in the hand, without asking the server */
	void Debug_Equip(int32 Slot);

	/** G-64, for the mirror: the tool in the own view and where it would lie in the body's hand; null = no tool in the view */
	class UStaticMeshComponent* GetViewToolOnBody(FTransform& OutRelative, FName& OutBone) const;

protected:
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Shaft;

	/** First-person forearm for the flashlight (held differently). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<UStaticMesh> FirstPersonArm_Flashlight;

	/** G-91: Pick, Axe, Rod, Lamp, five levels each, and the reel's five. Only the class default object holds them */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> ToolMeshes;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> ReelMeshes;

	/** G-86: one hook with its short line; its knot is the origin, it hangs down */
	UPROPERTY()
	TObjectPtr<UStaticMesh> HookMesh;

	/** G-82: only for the picture on the upgrade screen */
	UPROPERTY()
	TObjectPtr<UStaticMesh> BasketMesh;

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
	int32 EquippedToolSlot = 0;

	UPROPERTY(ReplicatedUsing = OnRep_FlashlightOn, BlueprintReadOnly, Category = "RocketYard|Tools")
	bool bFlashlightOn = false;

	/** G-01, G-168: the lamp's own switch (server only): what the player chose with T. The beam (bFlashlightOn) burns only while this is on,
	 *  he owns a lamp and no game keeps it dark, so a game gives him back what he had. */
	bool bFlashlightSwitchOn = false;
	/** G-296, looks only, on every machine: the beam is dimmed by what stands before it, softly like an eye that gets used to it */
	void UpdateFlashlightShare(float DeltaSeconds);
	float FlashlightShare = 1.f;
	float FlashlightShareWanted = 1.f;
	double NextFlashlightLook = 0.0;
	/** G-168, server: until when ServerDarkenLampFor holds */
	double LampDarkUntil = 0.0;
	/** G-01: server time of the last T press that counted (one toggle per FlashlightToggleCooldown) */
	double LastFlashlightToggleTime = -1.0;
	// G-15 fishing RPC guards (server clock): one cast per 0.4 s, reel taps and held changes on a budget, slaps 0.3 s apart
	double LastCastTime = -1.0;
	double LastReelTapTime = -1.0;
	double LastSlapTime = -1.0;
	/** G-177: when the wriggling fish left his hands, on the server and on his own machine (each by its own clock): IsSlapLocked */
	double FishGoneTime = -1.0;
	static constexpr double AfterSlapSeconds = 0.35;
	float ReelHeldBudget = 8.f;
	double LastReelHeldTime = 0.0;
	static constexpr double FlashlightToggleCooldown = 0.2;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Tools")
	TObjectPtr<AFishingBobber> ActiveFishingBobber;

	UPROPERTY(ReplicatedUsing = OnRep_HeldFloppingFish, BlueprintReadOnly, Category = "RocketYard|Fishing")
	TObjectPtr<ACaughtSeaActor> HeldFloppingFish;

	/** G-77: rows Level1..Level4 */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> UpgradeTable;

	/** G-150: one bit for each of Pick, Axe, Rod, Lamp that he owns: see RefreshOwnedTools. All of them until the server has looked for stands */
	UPROPERTY(ReplicatedUsing = OnRep_OwnedTools, BlueprintReadOnly, Category = "RocketYard|Tools")
	uint8 OwnedTools = AllTools;

	/** G-150, server: the ones he took from a stand; this is what a save keeps. A new prisoner has none */
	uint8 TakenTools = 0;
	/** G-150, this machine: the last time he was told to take a tool first */
	double LastToolHintTime = -100.0;

	/** Upgrade level (1..MaxToolLevel) of Pick, Axe, Rod, Lamp, Basket */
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
	void OnRep_HeldFloppingFish();

	UFUNCTION()
	void OnRep_ToolLevels();

	UFUNCTION()
	void OnRep_OwnedTools();

private:
	ACH_Prisoner* Prisoner() const;
	void ApplyToolLevelEffects();
	static const FToolUpgradeRow* LevelRow(int32 Level);
	bool ShouldShowToolOnBody() const;
	/** Relative to the body's right hand bone */
	FTransform ToolInBodyHand(int32 ToolIdx) const;
	void UpdateFirstPersonArm(float DeltaSeconds);
	/** G-55: the living hands of the own view, on the tool or free */
	void UpdateFirstPersonHands(float DeltaSeconds, bool bHoldsTool);
	void TriggerToolSwing();
	void UpdateToolSwing(float DeltaSeconds);
	/** G-167: the blow as the own view shows it. Only looks: when he may strike again and when it lands is not decided here */
	void ShowBlow(float DeltaSeconds);
	/** G-158: the rod gives under the line; made when the first line goes out. Every machine for itself */
	void UpdateRodBend(float DeltaSeconds);
	UPROPERTY(Transient)
	TObjectPtr<URYBentRod> BentRod;

	// ---- G-73: pushing the mine cart. Looks only, worked out on every machine for itself
	/** Is he pushing, and where are his hands; shows or hides the tool when that changes */
	void UpdatePush(float DeltaSeconds);
	void PlacePushHands(const struct FRYPushHold& Hold, bool bStarts, float DeltaSeconds);
	/** The own view: the tool sinks out of the picture and comes back up */
	void StowTool(float DeltaSeconds);
	/** Server: the swing's trace and its effect on what it hits, run when the blow lands */
	void ResolveSwingHit();
	/** G-150, his own machine: a click with empty hands at work that wants a tool he has not taken yet */
	void HintMissingTool();
	/** G-150: rock that only the pick opens */
	static bool IsRock(const AActor* Actor);
	/** G-174: a rock in the volcano's rooms on the way to the rocket: scenery, the pick does nothing to it */
	static bool IsSceneryRock(const AActor* Actor);

	/** Server: world times at which accepted swings land */
	TArray<double> PendingSwingHits;

	/** He leans on a cart / and has both hands on it (not while he strikes with the tool) */
	bool bPushHold = false;
	bool bPushHands = false;
	/** The tool is not shown because of it */
	bool bToolAway = false;
	/** 0 = the tool is where it is held, 1 = below the picture */
	float ToolStow = 0.f;
	bool bToolStowed = false;
	FRYPushGrip PushGrip;
	/** Across the cart, in its own axes: a palm stays on its place until he has moved on, then the hand goes after him */
	double PushAcross[2] = { 0.0, 0.0 };
	double PushFrom[2] = { 0.0, 0.0 };
	float PushStep[2] = { 1.f, 1.f };
	TWeakObjectPtr<ABrakeCart> NearCart;
	TWeakObjectPtr<ABrakeCart> PushedCart;
	double NextCartLook = 0.0;
	float LeanWeight = 0.f;
	float LeanDrop = 0.f;
	float LeanPace = 0.f;
	FVector PushLean = FVector::ZeroVector;

	bool bToolOnBody = false;
	float ToolSwingTimer = 0.f;
	static constexpr float FirstPersonSwingRecovery = 0.1f;
	float BlowTime = -1.f; // s since it began, < 0: none
	int32 BlowSlot = 0;
	int32 ShownSlot = 0;     // the tool he sees in his own hands
	bool bDrawsTool = false; // it only comes up into the view
	FVector BlowFromLoc = FVector::ZeroVector;
	FRotator BlowFromTurn = FRotator::ZeroRotator;
	double LastServerSwingTime = -10.0;
	bool bChargingCast = false;
	float CastChargeAlpha = 0.f;
	float ReelSpinAngle = 0.f;
	// G-18 (owning client): the last ore node this prisoner's blow landed on, for the mini-game HUD
	TWeakObjectPtr<AActor> HudToolTarget;
	double HudToolHitTime = -100.0;
	uint8 HudToolHitKind = 0;
	uint8 HudToolHitStreak = 0;
	FVector BaseToolRelLoc = FVector(46.f, 22.f, -26.f);
	FRotator BaseToolRelRot = FRotator(12.f, -15.f, 0.f);
};
