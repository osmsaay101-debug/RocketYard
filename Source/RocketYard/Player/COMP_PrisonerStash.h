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

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	TArray<FInventoryItemData> LegalBasket;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Stash")
	TArray<FInventoryItemData> SecretStash;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Economy")
	int32 PersonalBlackMarketCoins = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	float SuspicionLevel = 0.f;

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

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Stash")
	void AddLegalItem(const FInventoryItemData& NewItem);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Stash")
	void AddContrabandItem(const FInventoryItemData& NewItem);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void AddSuspicion(float Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void ReduceSuspicion(float Amount);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void ResetSuspicion();

	/** F6-01: server; puts a player's kept money, bags and suspicion back on a new pawn */
	void RestoreFromRecord(const struct FRYPrisonerRecord& Record);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	int32 ConfiscateContraband();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasContraband() const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Underwater")
	void EquipOxygenTank();

	/** Server: removes up to Count pieces of an item and returns how many were there.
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
	void Server_MoveOrSplitItem(bool bIsContraband, int32 FromSlot, int32 ToSlot, int32 QuantityToMove);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Stash")
	void Server_DropItemFromSlot(bool bIsContraband, int32 FromSlot, int32 QuantityToDrop);

	/** Converts 1 Fish at FromSlot into 1 Tallow (Ic Yagi) + 1 FishMeat (Balik Eti) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Stash")
	void Server_GutFishFromSlot(int32 FromSlot);

	/** G-89, server: what comes out of a fish: meat and fat as pieces, now and then a pearl into the hidden pocket */
	void GiveFishInside();

	/** G-89: goods are pieces in the world. From this far (cm) CountItem and TakeItem reach those that lie round the owner */
	static constexpr float GoodsReach = 300.f;

	/** G-76: it would find a place in the bag and not fall to the floor */
	bool HasRoomFor(const FInventoryItemData& Item) const;

	static constexpr int32 MaxLegalSlots = 12;
	static constexpr int32 MaxContrabandSlots = 9;

	static int32 FindFirstFreeSlotIndex(const TArray<FInventoryItemData>& Items, int32 MaxSlots);
	static void EnsureValidSlotIndices(TArray<FInventoryItemData>& Items, int32 MaxSlots);
	const FInventoryItemData* FindItemAtSlot(bool bIsContraband, int32 SlotIndex) const;

protected:
	UFUNCTION()
	void OnRep_VoicePitchState();

	/** Server: what is left of the changed pace (wears off like the voice) */
	float PaceTimeRemaining = 0.f;

private:
	/** Inside the ocean volume; air only runs out while the head is below the surface */
	bool bInWaterVolume = false;

	/** No free slot left: the item lands at the owner's feet instead of disappearing */
	void DropOverflow(const FInventoryItemData& Item, bool bContraband);

	void TellOwner(const FString& Message, ENotifySeverity Severity = ENotifySeverity::Info) const;
};
