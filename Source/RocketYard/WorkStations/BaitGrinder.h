// Rocket Yard - G-199: the grinder beside the fisher's hut. It takes what is good for nothing else, a spoiled fish: thrown in at the top it goes between
// the rollers, and whoever threw it gets a few dollars (DT_Economy, GrinderPayLeast to GrinderPayMost). The server takes the fish and pays, once for each.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "BaitGrinder.generated.h"

class ACaveOddity;
class ACH_Prisoner;
class UAudioComponent;
class USoundBase;
class UStaticMeshComponent;
struct FInventoryItemData;

UCLASS()
class ROCKETYARD_API ABaitGrinder : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ABaitGrinder();
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** One fish is ground in this time, then it is paid for (s) */
	static constexpr float GrindSeconds = 1.8f;

	/** Only a spoiled fish goes in */
	static bool Takes(const FInventoryItemData& Item);
	/** Every machine: the line for somebody who aims at it with this in his hands */
	FText PromptFor(const FInventoryItemData& Item, const FString& Name) const;
	/** Server: he throws in what he holds. false = it stays in his hands. Can destroy the piece */
	bool ThrowIn(ACaveOddity* Piece, ACH_Prisoner* Who);

	/** With empty hands: it only says what it is for */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** Every machine: what is seen and heard of one fish, from the hands to the spout */
	void ShowGrind(FName Kind, float Kg, const FVector& From);
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") bool IsBusy() const { return bBusy; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GrinderBody;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GrinderWheel;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GrinderRollerA;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GrinderRollerB;
	/** The fish on its way in */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> GrinderFish;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UAudioComponent> GrinderMotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UAudioComponent> GrinderTeeth;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sound") TObjectPtr<USoundBase> CoinSound;

	UPROPERTY(Replicated) bool bBusy = false;

	UFUNCTION(NetMulticast, Reliable) void Multicast_Grind(FName Kind, float Kg, FVector_NetQuantize From);

private:
	void Pay();
	/** Server: who threw it in; gone by then = nobody is paid */
	TWeakObjectPtr<ACH_Prisoner> Payee;
	FTimerHandle PayTimer;
	// Every machine: what is seen and heard
	float Since = 100.f;
	float Speed = 0.f;
	float Turned = 0.f;
	float NextMash = 0.f;
	FVector FishFrom = FVector::ZeroVector;
};
