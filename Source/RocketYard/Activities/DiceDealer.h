#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "DiceDealer.generated.h"

class UBoxComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class USoundBase;

/** G-15: one roll of the table, replicated so everybody near sees the same dice tumble and land */
USTRUCT(BlueprintType)
struct FRYDiceRoll
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly) int32 RollId = 0;
	/** Player die A, player die B, house die A, house die B (1..6) */
	UPROPERTY(BlueprintReadOnly) TArray<uint8> Faces;
	UPROPERTY(BlueprintReadOnly) TObjectPtr<APawn> Roller;
	UPROPERTY(BlueprintReadOnly) bool bWon = false;
	/** When it was rolled (server clock): an old roll is not thrown again for a late joiner */
	UPROPERTY(BlueprintReadOnly) double ServerTime = 0.0;
};

/** Night-time dice against the house at the casino boat gangway, for in-game cash */
UCLASS()
class ROCKETYARD_API ADiceDealer : public APrisonMiniGameActor
{
	GENERATED_BODY()

public:
	ADiceDealer();

	virtual void BeginPlay() override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Dice; }
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** G-15: the last roll on the table (the dice land on these faces on every machine) */
	UPROPERTY(ReplicatedUsing = OnRep_LastRoll, BlueprintReadOnly, Category = "RocketYard|Dice")
	FRYDiceRoll LastRoll;

	/** Client: the face each die shows once it has landed (0 while in the air), for tests */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Dice")
	int32 GetShownFace(int32 DieIndex) const;

	/** Client: rolls animated here (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Dice")
	int32 LocalRollsShown = 0;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> DieMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> DiceClackSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> DiceShakeSound;

	/** Die edge, cm (big enough to read the pips from the table side) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Dice")
	float DieSize = 5.f;

protected:
	UFUNCTION()
	void OnRep_LastRoll();
	void BuildDice();
	void AnimateDice(float T);
	FQuat FaceUpQuat(int32 Face, float Yaw) const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Dice;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> DicePips;

	struct FDieFlight
	{
		FVector From = FVector::ZeroVector;
		FVector To = FVector::ZeroVector;
		FQuat StartRot = FQuat::Identity;
		FQuat EndRot = FQuat::Identity;
		FVector SpinAxis = FVector::UpVector;
		float Spins = 2.f;
		int32 Face = 1;
		int32 BouncesHeard = 0;
	};
	TArray<FDieFlight> Flights;
	float RollClock = -1.f;
	bool bLanded = false;

	bool IsOpen() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> DealerMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> TableLight;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	/** The roll animation on the client takes about this long; no second bet before it ends */
	TMap<TWeakObjectPtr<const APC_PrisonerController>, double> NextRollTime;
	double TableBusyUntil = 0.0;
	int32 SeenRollId = 0;
};
