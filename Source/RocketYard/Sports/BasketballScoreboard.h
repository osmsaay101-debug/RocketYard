#pragma once

#include "CoreMinimal.h"
#include "Sports/SportsScoreboard.h"
#include "BasketballScoreboard.generated.h"

/** SM_Dorm_Hoop (build_dorm_fields_g27.py): origin on the ground under the middle of the ring, the field on its +X side */
namespace RYBasketHoop
{
	const FName Tag(TEXT("RY_Hoop"));
	constexpr double RingZ = 305.0;
	constexpr double RingRadius = 22.5;
	constexpr double NetLength = 42.0;
	/** SM_Dorm_CourtGround: from its edge to the painted lines, and from behind the ring to the line there */
	constexpr double Line = 15.0;
}

/**
 * G-179: the scoreboard beside the basketball half court. Both teams play at the one ring: 2 points, 3 from behind the arc. Who takes the ball from the
 * other team has to go out behind the arc with it first. Without a match every basket counts for whoever threw it: the first one who scores is
 * red, the next one blue.
 */
UCLASS()
class ROCKETYARD_API ABasketballScoreboard : public ASportsScoreboard
{
	GENERATED_BODY()

public:
	static void SpawnForCourt(UWorld* World);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Basketball", meta = (WorldContext = "Context"))
	static ABasketballScoreboard* SpawnForCourtPicture(const UObject* Context, int32 Red, int32 Blue);

	virtual ERYSport GetSport() const override { return ERYSport::Basketball; }

	/** The ring nearest to this place: its middle under it on the ground, X the way out to the field. False: there is none */
	static bool FindRing(const UWorld* World, const FVector& Near, FTransform& Out);
	/** Behind the painted arc (from there a throw is worth 3) */
	bool IsBehindArc(const FVector& Where) const;

protected:
	/** From the ring to where the ball is given in: a little behind the arc (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Basketball")
	float StartBehindArc = 70.f;

	virtual void FindField() override;
	virtual FVector GetCheerSpot(int32 Team) const override { return Ring.GetLocation(); }
	virtual void WatchBall(ASportsBall* Ball, float DeltaSeconds) override;
	virtual FVector GetStartSpot() const override;
	virtual void JudgeOut(const FVector& Where, int32 LastTeam, int32& OutTeam, FVector& OutSpot) const override;
	virtual bool JudgeFoul(const FVector& Where, int32 AgainstTeam, FVector& OutSpot) const override;

private:
	static ABasketballScoreboard* SpawnHere(UWorld* World);
	int32 FreeTeamOf(ACH_Prisoner* Who);

	FTransform Ring;
	FVector Last = FVector::ZeroVector;
	bool bLastKnown = false;
	double NextBasket = 0.0;
};
