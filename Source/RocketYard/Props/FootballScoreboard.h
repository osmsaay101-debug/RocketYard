#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "FootballScoreboard.generated.h"

class ASportsBall;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/** SM_Dorm_Goal (build_dorm_fields_g27.py): origin on the ground under the middle of the bar, open to +Y. Middle of the posts and of the bar, their radius */
namespace RYFootballGoal
{
	const FName Tag(TEXT("RY_Goal"));
	constexpr double PostX = 175.0;
	constexpr double BarZ = 225.0;
	constexpr double PostRadius = 4.0;
	/** No net reaches further back than this */
	constexpr double Back = 125.0;
}

/**
 * G-151: the scoreboard beside the football pitch, and the referee.
 *
 * The server watches the footballs: one that goes over a goal's line between the posts counts for the team that attacks this goal, everybody
 * hears it, and the ball goes back to the centre spot. Red defends the goal with the red bands, blue the other one; the bands are drawn here, on
 * every machine. [F] sets both numbers to 0. The score belongs to this game only and is not saved.
 */
UCLASS()
class ROCKETYARD_API AFootballScoreboard : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFootballScoreboard();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Server: the board beside the pitch whose two goals stand on the map */
	static void SpawnForPitch(UWorld* World);
	/** The same for a picture in the editor, with this score */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Football", meta = (WorldContext = "Context"))
	static AFootballScoreboard* SpawnForPitchPicture(const UObject* Context, int32 Red, int32 Blue);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Hold; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Football")
	TObjectPtr<UStaticMeshComponent> Board;

	/** Red tens, red ones, blue tens, blue ones; each hangs on the rod of its window */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Football")
	TArray<TObjectPtr<UStaticMeshComponent>> Cards;

	/** The coloured bands on the red and on the blue goal */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Football")
	TArray<TObjectPtr<UStaticMeshComponent>> Marks;

	/** Red, blue */
	UPROPERTY(ReplicatedUsing = OnRep_Score)
	uint8 Score[2] = { 0, 0 };

	UFUNCTION()
	void OnRep_Score();

	/** The cheer at the goal the ball went into (0 = red) */
	UFUNCTION(NetMulticast, Reliable)
	void Multicast_Goal(uint8 Side);

	/** So long the ball lies in the net after a goal (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float ReturnSeconds = 2.5f;

	/** From the middle of the board to the prisoner who resets it (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float UseRange = 330.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float UseCooldown = 1.f;

	/** From the edge of the pitch to the board (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float FromPitch = 68.f;

	/** A card goes up on its rod, shows the next number, falls back and swings out (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float CardUpSeconds = 0.2f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float CardFallSeconds = 0.28f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football|Sound")
	TObjectPtr<USoundBase> GoalSound;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football|Sound")
	TObjectPtr<USoundBase> CardSound;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football|Sound")
	TObjectPtr<USoundAttenuation> GoalAttenuation;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football|Sound")
	TObjectPtr<USoundAttenuation> CardAttenuation;

private:
	struct FCard
	{
		uint8 Shown = 0;
		/** Since it began to go up (s); below 0 = it hangs still */
		float Time = -1.f;
	};

	/** Server: what a football did a moment ago */
	struct FWatch
	{
		TWeakObjectPtr<ASportsBall> Ball;
		FVector Last = FVector::ZeroVector;
		/** Last is where it was by itself, not in somebody's hands */
		bool bKnown = false;
		/** It was judged and has not come out of the goal since */
		bool bInGoal = false;
		/** Then it goes back to the centre spot; 0 = no goal */
		double BackAt = 0.0;
	};

	static AFootballScoreboard* SpawnBeside(UWorld* World);
	/** Finds the goals and puts the bands on them (every machine) */
	void FindGoals();

	uint8 WantedDigit(int32 Card) const;
	void ShowDigit(int32 Card, uint8 Digit);
	/** True while a card moves */
	bool SwingCards(float DeltaSeconds);

	// Server
	void WatchBalls(float DeltaSeconds);
	bool WentIn(int32 Side, const FVector& From, const FVector& To, double Radius) const;
	bool IsInGoal(const FVector& Where, double Radius) const;

	/** Red, blue */
	TWeakObjectPtr<AActor> Goals[2];
	FCard CardStates[4];
	TArray<FWatch> Watched;
	/** On the ground, between the goals */
	FVector CentreSpot = FVector::ZeroVector;
	double NextUseTime = 0.0;
};
