#pragma once

#include "CoreMinimal.h"
#include "Sports/SportsScoreboard.h"
#include "FootballScoreboard.generated.h"

class UGoalNetComponent;

/** SM_Dorm_Goal (build_dorm_fields_g27.py): origin on the ground under the middle of the bar, open to +Y. Middle of the posts and of the bar, their radius */
namespace RYFootballGoal
{
	const FName Tag(TEXT("RY_Goal"));
	constexpr double PostX = 175.0;
	constexpr double BarZ = 225.0;
	constexpr double PostRadius = 4.0;
	/** No net reaches further back than this, also with a ball in it (G-192) */
	constexpr double Back = 155.0;
	/** SM_Dorm_PitchGround: from its edge to the painted side line, and from its end to the goal line */
	constexpr double SideLine = 25.0;
	constexpr double GoalLine = 165.0;
}

/**
 * G-151: the scoreboard beside the football pitch.
 *
 * The server watches the football: one that goes over a goal's line between the posts counts for the team that attacks this goal, everybody
 * hears it, and the ball goes back to the centre spot. Red defends the goal with the red bands, blue the other one; the bands are drawn here, on
 * every machine. The score belongs to this game only and is not saved. G-179: matches, with everything in ASportsScoreboard.
 */
UCLASS()
class ROCKETYARD_API AFootballScoreboard : public ASportsScoreboard
{
	GENERATED_BODY()

public:
	AFootballScoreboard();

	/** Server: the board beside the pitch whose two goals stand on the map */
	static void SpawnForPitch(UWorld* World);
	/** The same for a picture in the editor, with this score */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Football", meta = (WorldContext = "Context"))
	static AFootballScoreboard* SpawnForPitchPicture(const UObject* Context, int32 Red, int32 Blue);

	virtual ERYSport GetSport() const override { return ERYSport::Football; }

protected:
	/** The coloured bands on the red and on the blue goal */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Football")
	TArray<TObjectPtr<UStaticMeshComponent>> Marks;

	/** G-192 */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Football")
	TArray<TObjectPtr<UGoalNetComponent>> Nets;

	/** So long the ball lies in the net after a goal without a match (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Football")
	float ReturnSeconds = 2.5f;

	virtual void FindField() override;
	virtual FVector GetCheerSpot(int32 Team) const override;
	virtual void WatchBall(ASportsBall* Ball, float DeltaSeconds) override;
	virtual FVector GetStartSpot() const override { return CentreSpot; }
	virtual void JudgeOut(const FVector& Where, int32 LastTeam, int32& OutTeam, FVector& OutSpot) const override;
	virtual bool JudgeFoul(const FVector& Where, int32 AgainstTeam, FVector& OutSpot) const override;
	virtual bool NeedsKeeper() const override { return true; }
	virtual bool IsKeeperAt(int32 Team, const FVector& Where) const override;

private:
	static AFootballScoreboard* SpawnHere(UWorld* World);
	bool WentIn(int32 Side, const FVector& From, const FVector& To, double Radius) const;
	bool IsInGoal(const FVector& Where, double Radius) const;

	/** Red, blue */
	TWeakObjectPtr<AActor> Goals[2];
	/** On the ground, between the goals */
	FVector CentreSpot = FVector::ZeroVector;

	// Server: what the ball did a moment ago
	FVector Last = FVector::ZeroVector;
	/** Last is where it was by itself, not in somebody's hands */
	bool bLastKnown = false;
	/** It was judged and has not come out of the goal since */
	bool bInGoal = false;
	/** Then it goes back to the centre spot; 0 = no goal */
	double BackAt = 0.0;
};
