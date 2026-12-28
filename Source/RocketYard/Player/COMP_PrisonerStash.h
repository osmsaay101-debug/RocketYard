#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/RocketYardTypes.h"
#include "COMP_PrisonerStash.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnOxygenDepleted);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnVoicePitchChanged, float, Semitones, float, TimeRemaining);

UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerStash : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerStash();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** G-77: the belt bag, contraband only (MaxContrabandSlots). Goods are pieces in the world (ACaveOddity::IsGoods) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	TArray<FInventoryItemData> SecretStash;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Economy")
	int32 PersonalBlackMarketCoins = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bHasXRayProofBag = false;

	/** Diving tank from the black market: twice the air */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Underwater")
	bool bHasOxygenTank = false;

	/** G-83: the soil vacuum from the black market: tool slot 5 */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	bool bHasSoilVacuum = false;

	/** G-84: the chainsaw from the black market: tool slot 6 */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	bool bHasChainSaw = false;

	/** G-87: the throw net from the black market: tool slot 8 */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	bool bHasFishingNet = false;

	/** G-240: felt under his shoes: guards hear his steps only from near (AAI_GuardPatrol::HearStepsOf) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	bool bHasFeltSoles = false;

	/** G-240: a pass. The first guard who catches sight of him at night reads it and keeps it; then nobody minds him for a while */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	bool bHasPass = false;

	/** Server: world time until which the pass he has shown is good */
	double PassGoodUntil = -1.0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsInSolitaryCell = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Underwater")
	float CurrentOxygen = 100.f;

	UPROPERTY(Replicated, EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Underwater")
	float MaxOxygen = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Underwater")
	float OxygenDrainRate = 12.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Underwater")
	float OxygenRecoverRate = 25.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Underwater")
	bool bIsUnderwater = false;

	/** Replicated VOIP voice pitch shift in semitones (+7 = Helium squeaky, -6 = SF6 deep giant, 0 = normal). */
	UPROPERTY(ReplicatedUsing = OnRep_VoicePitchState, BlueprintReadOnly, Category = "RocketYard|Voice")
	float VoicePitchSemitones = 0.f;

	/** Remaining duration in seconds (decays 2x faster outdoors in fresh oxygen air). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Voice")
	float VoiceEffectTimeRemaining = 0.f;

	/** G-43: cave gas: walking, running and tool swings go this much faster (> 1) or slower (< 1); 1 = normal */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Voice")
	float BodyPace = 1.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Voice")
	bool bIsInsideCave = false;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnOxygenDepleted OnOxygenDepleted;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Events")
	FOnVoicePitchChanged OnVoicePitchChanged;

	/** Goods: into the hands or before his feet as pieces (G-89) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Stash")
	void AddLegalItem(const FInventoryItemData& NewItem);

	/** Into the belt bag; when that is full it falls to the ground. Goods never get in (G-77) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Stash")
	void AddContrabandItem(const FInventoryItemData& NewItem);

	/** F6-01: server; puts a player's kept money and bags back on a new pawn */
	void RestoreFromRecord(const struct FRYPrisonerRecord& Record);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	int32 ConfiscateContraband();

	/** G-224, server: takes only the pieces for which Which says yes (counted one by one, in the order they lie in SecretStash). Returns how many */
	int32 ConfiscatePieces(TFunctionRef<bool(int32)> Which);

	/** G-183: eaten by the open-sea shark; clears all carried contraband items regardless of bag upgrades */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	int32 ClearAllInventoryForShark();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasContraband() const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Underwater")
	void EquipOxygenTank();

	/** Server: removes up to Count pieces of an item and returns how many were there. bContraband: from the belt bag, else the goods
	 *  he holds or that lie round him (GoodsReach).
	 *  With the admin "all items, unlimited" cheat nothing is removed and Count is returned (G-13). */
	int32 TakeItem(bool bContraband, FName ItemId, int32 Count);

	/** How many pieces of an item are held; InfiniteItemCount with the admin "all items, unlimited" cheat */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	int32 CountItem(bool bContraband, FName ItemId) const;

	/** Server: uses up Count pieces if they are all there (none are taken otherwise). Always true with the cheat. */
	bool TryConsumeItem(bool bContraband, FName ItemId, int32 Count = 1);

	/** True while the owner has the host-only "all items, unlimited" admin cheat (G-13) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasInfiniteItems() const;

	/** G-83: bought, or lent by the "all items, unlimited" cheat (every machine) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasSoilVacuum() const { return bHasSoilVacuum || HasInfiniteItems(); }

	/** G-84: the same for the chainsaw */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasChainSaw() const { return bHasChainSaw || HasInfiniteItems(); }

	/** G-87: and for the throw net */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasFishingNet() const { return bHasFishingNet || HasInfiniteItems(); }

	/** What CountItem reports for any item while the cheat is on */
	static constexpr int32 InfiniteItemCount = 999;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	void AddPersonalCoins(int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	bool SpendPersonalCoins(int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Economy")
	int32 DropPersonalCash(float DropPercent, const FVector& SpawnLocation);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Underwater")
	void SetUnderwater(bool bNewUnderwater);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Underwater")
	void TickOxygen(float DeltaTime);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Economy")
	void Server_DepositToSharedVault(int32 Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voice")
	void ApplyVoicePitchEffect(float Semitones, float DurationSeconds);

	/** G-43: the voice and the body's pace change together, for the same time */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voice")
	void ApplyGasEffect(float Semitones, float Pace, float DurationSeconds);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voice")
	void SetInsideCave(bool bNewInsideCave);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	float GetVoicePitchMultiplier() const;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Stash")
	void Server_MoveOrSplitItem(int32 FromSlot, int32 ToSlot, int32 QuantityToMove);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Stash")
	void Server_DropItemFromSlot(int32 FromSlot, int32 QuantityToDrop);

	/** G-89: goods are pieces in the world. From this far (cm) CountItem and TakeItem reach those that lie round the owner */
	static constexpr float GoodsReach = 300.f;

	/** G-76: it would find a place in the bag and not fall to the floor */
	bool HasRoomFor(const FInventoryItemData& Item) const;

	/** G-77: the slots of the belt bag. G-238: four, and each holds GetBagDepth() pieces of the same item */
	static constexpr int32 MaxContrabandSlots = 4;
	/** G-238: pieces one slot holds: the level of the bag, bought at the bench (DT_ToolUpgrades, BagDepth). Every machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	int32 GetBagDepth() const;

	/** The slots it has right now: more than MaxContrabandSlots only while a save from before G-77 fills them (nothing new gets in) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	int32 GetBagSlots() const { return FMath::Max(MaxContrabandSlots, SecretStash.Num()); }

	const FInventoryItemData* FindItemAtSlot(int32 SlotIndex) const;

protected:
	UFUNCTION()
	void OnRep_VoicePitchState();

	/** Server: what is left of the changed pace (wears off like the voice) */
	float PaceTimeRemaining = 0.f;

private:
	/** Inside the ocean volume; air only runs out while the head is below the surface */
	bool bInWaterVolume = false;

	/** How many more pieces of this item find a place */
	int32 RoomFor(FName ItemId) const;

	/** Onto the same item or into a free slot; bEvenWhenFull: what an older save holds is never lost */
	void PutInBag(const FInventoryItemData& Item, bool bEvenWhenFull);

	/** Every item gets a slot of its own (0 .. GetBagSlots() - 1), those that have one keep it */
	void EnsureValidSlots();

	/** No free slot left: the item lands at the owner's feet instead of disappearing */
	void DropOverflow(const FInventoryItemData& Item);

	void TellOwner(const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info) const;
};
