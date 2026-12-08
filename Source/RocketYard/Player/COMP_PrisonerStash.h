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

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsInSolitaryCell = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Underwater")
	float CurrentOxygen = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Underwater")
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

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	int32 ConfiscateContraband();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Stash")
	bool HasContraband() const;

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

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Voice")
	void SetInsideCave(bool bNewInsideCave);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Voice")
	float GetVoicePitchMultiplier() const;

protected:
	UFUNCTION()
	void OnRep_VoicePitchState();
};
