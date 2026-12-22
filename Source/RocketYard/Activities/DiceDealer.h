#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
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

/** Night-time dice against the house on the casino ship (G-09), for in-game cash.
 *  G-22: one player at a time on a 2D task screen (RYTaskDice). The screen sends the throw; the server takes the stake,
 *  rolls, pays and answers with the faces; everybody near still sees the 3D dice tumble on the table. */
UCLASS()
class ROCKETYARD_API ADiceDealer : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ADiceDealer();

	virtual void BeginPlay() override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Dice; }
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IRYTactileStation (G-22)
	virtual ERYTask TaskGame() const override { return ERYTask::Dice; }
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual float TactileRange() const override { return PlayRange; }

	/** G-09: which of the casino ship's dice tables this is (set when it is spawned) */
	UPROPERTY(ReplicatedUsing = OnRep_TableIndex, BlueprintReadOnly, Category = "RocketYard|Dice")
	int32 TableIndex = 0;

	/** Every machine: the dealer stands at a table of the casino ship, so this actor's own table goes */
	void UseShipTable();

	/** G-50: the croupier's own body and idle */
	void DressDealer(class USkeletalMesh* Body, class UAnimSequence* Idle);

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

	/** Every machine: the casino ship (if it is there already) takes this table aboard */
	UFUNCTION()
	void OnRep_TableIndex();

	/** The dice roll on one of the casino ship's own tables, in front of the dealer (UseShipTable) */
	bool bShipTable = false;

	/** The casino ship, or null on a map without its model */
	const class ACasinoShipBase* FindShip() const;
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

	int32 SeenRollId = 0;

	// ---- server
	/** Takes the stake, rolls and pays; the answer goes to the player's screen */
	void ServerRoll(APC_PrisonerController* Player, int32 Bet);
	/** While somebody plays: the pocket changed, or morning came */
	void ServerWatchTable();
	/** Faces null: no roll (a refusal, or only news about the pocket) */
	void ServerAnswer(APC_PrisonerController* Player, const TArray<uint8>* Faces, int32 Payout, int32 Error);
	static int32 CoinsOf(const APC_PrisonerController* Player);

	/** Who is at the table */
	TWeakObjectPtr<APC_PrisonerController> TablePlayer;
	/** One throw at a time: no second bet while the dice are in the air */
	double TableBusyUntil = 0.0;
	double LastRollTime = -1000.0;
	/** What to tell a player who leaves before the dice have landed on the screen */
	FString LastRollText;
	int32 CoinsSent = 0;
	/** When the player's screen was told that morning came (0: still night) */
	double ClosedTime = 0.0;
	double NextWatchTime = 0.0;
};
