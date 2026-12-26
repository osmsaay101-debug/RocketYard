#pragma once

#include "CoreMinimal.h"
#include "Core/RYAvatarTypes.h"
#include "GameFramework/Actor.h"
#include "Sports/SportsMatchRules.h"
#include "HoopFlight.generated.h"

class ACH_Prisoner;
class UAnimSequence;
class USoundBase;

/** The whole way, decided by the server at the take-off; every machine draws it from its clock */
USTRUCT()
struct FRYHoopFlight
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<ACH_Prisoner> Who;

	UPROPERTY()
	ERYShot Kind = ERYShot::Layup;

	/** The server's clock */
	UPROPERTY()
	double Began = 0.0;

	/** His feet: where he jumps off, under the ring, where he comes down */
	UPROPERTY()
	FVector_NetQuantize10 From = FVector::ZeroVector;
	UPROPERTY()
	FVector_NetQuantize10 Top = FVector::ZeroVector;
	UPROPERTY()
	FVector_NetQuantize10 Land = FVector::ZeroVector;

	/** Where he looks on the way up, and at the end */
	UPROPERTY()
	float YawUp = 0.f;
	UPROPERTY()
	float YawLand = 0.f;
};

/**
 * G-179: a lay-up or a dunk. The prisoner is held on Seat, which goes up to the ring and down again on every machine by the server's clock, while his
 * whole body plays the clip of it. After a dunk he turns round to the court and poses; his own view goes before him for that.
 */
UCLASS()
class ROCKETYARD_API AHoopFlight : public AActor
{
	GENERATED_BODY()

public:
	AHoopFlight();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** The one this prisoner is in, on every machine */
	static AHoopFlight* Of(const ACH_Prisoner* Prisoner);

	/** Every machine: near enough to a ring, on the run towards it, the ball in his hands? */
	static bool CanStart(const ACH_Prisoner* Prisoner, ERYShot Kind);
	/** Server; CanStart is checked here again, and the energy is taken */
	static AHoopFlight* Start(ACH_Prisoner* Prisoner, ERYShot Kind);
	/** The ball in the clip's hand (world); false once it has left it */
	static bool GetBallPlace(const ACH_Prisoner* Prisoner, float BallRadius, FTransform& Out);

	/** Server: he has had enough of posing */
	void EndPose();
	ERYAvatarMood GetMood() const;
	bool IsDunk() const { return Way.Kind == ERYShot::Dunk; }
	/** Seconds since the jump began */
	float GetAge() const;

	/** Pictures and tests: holds it at this second of the clip */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Sports")
	static AHoopFlight* Debug_StartAt(ACH_Prisoner* Prisoner, bool bDunk, float HoldAt);

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Sports")
	TObjectPtr<USceneComponent> Root;

	/** His feet are here */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Sports")
	TObjectPtr<USceneComponent> Seat;

	UPROPERTY(ReplicatedUsing = OnRep_Way)
	FRYHoopFlight Way;

	UFUNCTION()
	void OnRep_Way();

	/** From under the ring (cm): so near, so far one can jump off */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	FVector2D Range = FVector2D(110.0, 420.0);

	/** He runs at least so fast towards it: lay-up, dunk (cm/s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	FVector2D RunSpeed = FVector2D(170.0, 420.0);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	FVector2D Energy = FVector2D(9.0, 20.0);

	/** In a match: whoever of the other team jumps this near to him when the ball leaves his hand strikes it away, this often (lay-up, dunk) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	float BlockRange = 190.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	FVector2D BlockChance = FVector2D(0.6, 0.3);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	TObjectPtr<UAnimSequence> LayupAnim;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Sports")
	TObjectPtr<UAnimSequence> DunkAnim;

private:
	double ServerNow() const;
	/** The feet and the yaw at this second */
	void GetPlace(float Age, FVector& OutFeet, float& OutYaw) const;
	void PlaceSeat();
	void PlayBody();
	/** Server: the ball goes in, or is struck away */
	void LetGo();
	void Finish();
	/** The own view: behind him on the way up, before him for the pose */
	void TickView(float DeltaSeconds);
	void GiveViewBack();

	bool bPlayed = false;
	bool bLetGo = false;
	bool bDone = false;
	FVector RingMiddle = FVector::ZeroVector;
	float HeldAt = -1.f;

	bool bHasView = false;
	bool bWasThird = false;
	FRotator View = FRotator::ZeroRotator;
};
