// Rocket Yard - G-169: the shark of the open sea. Whoever swims away from the islands gets company: it comes up and circles him, its fin out of
// the water. Towards the shore it lets him go; farther out, too long out there or too near to it, it comes for him, and he wakes up in the dorm.
// It looks and swims like the one on the rod (ASeaShark). The server decides and steers, every machine draws it between the server's words. The
// numbers are in DT_OpenSeaShark; how far the shore is, URYIslandSafety knows.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "OpenSeaShark.generated.h"

class ACH_Prisoner;
class APlayerController;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/** The one row ("Default") of DT_OpenSeaShark. Centimetres, seconds, degrees */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FOpenSeaSharkRow : public FTableRowBase
{
	GENERATED_BODY()

	/** So far from the shore it comes up; back inside CalmDistance it leaves him alone; beyond BiteDistance it comes for him */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float WarnDistance = 1400.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float CalmDistance = 1150.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float BiteDistance = 2400.f;
	/** So long it only circles him. The time stands still while he comes nearer to the shore at HomeSpeed at least */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float Patience = 10.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float HomeSpeed = 60.f;
	/** Nearer to the middle of its body than this he asks for it, from twice RiseSeconds on */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float TooNear = 360.f;
	/** The way up; it bites nobody before that is over */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float RiseSeconds = 2.5f;
	/** So long out of the water and it gives up */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Limits") float DrySeconds = 1.2f;

	/** Its circles and its speed, first at the warning, then at the end of its patience or before the bite distance */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float CircleWide = 620.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float CircleTight = 460.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float CircleSlow = 430.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float CircleFast = 680.f;
	/** The middle of the circles follows him slower than he swims (300), but stays this near: who swims towards the shark gets to it. Homeward it
	 *  keeps up with him, so that he never meets it on his way back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float FollowSpeed = 220.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Circles") float FollowSlack = 240.f;

	/** It takes a run first, away from him; then straight at him */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float RunUpSeconds = 1.1f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float ChargeSpeed = 1350.f;
	/** Has him at the latest after this time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float ChargeSecondsMost = 4.f;
	/** From its mouth to the middle of his body */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float BiteReach = 130.f;
	/** The jaws close after SnapSeconds; at the end of BiteSeconds he wakes up in the dorm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float SnapSeconds = 0.4f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float BiteSeconds = 1.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float DiveSpeed = 260.f;
	/** His screen stays dark this long after he has woken up, then it opens in the same time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float DarkSeconds = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Attack") float LeaveSeconds = 3.f;

	/** Times as big as the one on the rod (250 long) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float Size = 1.7f;
	/** The middle of its body below the surface: only the fin is out of the water */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float FinDepth = 60.f;
	/** The body's swing at full speed (the material's Swing) and the widest it opens its jaw (the material's Jaw, degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float SwingCm = 55.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float JawDegrees = 34.f;

	/** Never fails: without the table it is these numbers */
	static const FOpenSeaSharkRow& Get();
};

UENUM(BlueprintType)
enum class EOpenSeaSharkPhase : uint8
{
	/** Comes up and swims round him */
	Circling,
	Charging,
	/** Has him in its jaws and takes him down */
	Biting,
	/** Down and away */
	Leaving
};

/** All that the rules and the course read of the world at one moment */
struct FOpenSeaLook
{
	/** Seconds since he was in the water last; very long when he is gone */
	float DryFor = 0.f;
	/** From the shore, and how fast he comes nearer to it (cm/s, below 0: farther out) */
	float Shore = 0.f;
	float Homeward = 0.f;
	/** From the middle of its body to him, and from its mouth */
	float Apart = 1000.f;
	float ToMouth = 1000.f;
	/** Where he is, how he moves (cm/s), and the way out to the open sea from there */
	FVector2D At = FVector2D::ZeroVector;
	FVector2D Way = FVector2D::ZeroVector;
	FVector2D Out = FVector2D(1.0, 0.0);
};

/** When it does what. No world and no clock of its own: RocketYard.IslandSea.Shark tests it with bots */
struct ROCKETYARD_API FOpenSeaRules
{
	EOpenSeaSharkPhase Phase = EOpenSeaSharkPhase::Circling;
	/** Seconds in this phase, and what he has used up of its patience */
	float Age = 0.f;
	float Waited = 0.f;

	static bool ComesUp(const FOpenSeaSharkRow& R, float Shore) { return Shore > R.WarnDistance; }
	static bool GoesHome(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look) { return Look.Homeward >= R.HomeSpeed; }
	/** One step in time; true when another phase begins */
	bool Step(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Dt);
	/** 0 it has only just come .. 1 it will come for him any moment */
	float Closing(const FOpenSeaSharkRow& R, float Shore) const;
};

/** Its way through the water, on the server. It can only turn so fast, so all of it is bows */
struct ROCKETYARD_API FOpenSeaCourse
{
	FVector2D At = FVector2D::ZeroVector;
	float Yaw = 0.f;
	float Speed = 0.f;
	/** Degrees per second in the last step */
	float YawRate = 0.f;
	/** The middle of its circles, and which way round: 1 or -1 */
	FVector2D Hub = FVector2D::ZeroVector;
	float Round = 1.f;
	/** Its run is long enough, now it comes */
	bool bComes = false;

	/** It comes up on the side of the open sea */
	void Begin(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float InRound);
	/** One step in time of what it does in this phase */
	void Go(const FOpenSeaSharkRow& R, const FOpenSeaRules& Rules, const FOpenSeaLook& Look, float Dt);
	FVector2D Mouth(const FOpenSeaSharkRow& R) const;

private:
	void Circle(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Closing, float Dt);
	void Charge(const FOpenSeaSharkRow& R, const FOpenSeaLook& Look, float Age, float Dt);
	/** ToYaw is where it wants to look, Ahead how fast that turns by itself, Most how fast it can turn (degrees per second) */
	void Swim(float ToYaw, float Ahead, float Most, float ToSpeed, float SpeedUp, float Dt);
};

USTRUCT()
struct FOpenSeaSharkState
{
	GENERATED_BODY()

	UPROPERTY() EOpenSeaSharkPhase Phase = EOpenSeaSharkPhase::Circling;
	/** The server's clock when the phase began */
	UPROPERTY() double Since = 0.0;
	UPROPERTY() TObjectPtr<ACH_Prisoner> Prey;
};

/** Where it was at a moment of the server's clock, and how it went on from there */
USTRUCT()
struct FOpenSeaSharkWord
{
	GENERATED_BODY()

	UPROPERTY() FVector_NetQuantize10 At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() float YawRate = 0.f;
	UPROPERTY() float Speed = 0.f;
	UPROPERTY() float Climb = 0.f;
	UPROPERTY() uint8 Closing = 0;
	UPROPERTY() double Time = 0.0;
};

UCLASS(NotPlaceable)
class ROCKETYARD_API AOpenSeaShark : public AActor
{
	GENERATED_BODY()

public:
	AOpenSeaShark();

	/** Server: he swims, this far from the shore, and that is the nearest point of it. One comes up when it is time and he has none yet */
	static AOpenSeaShark* ComeUp(ACH_Prisoner& Swimmer, double FromShore, const FVector2D& NearestShore);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Shark") EOpenSeaSharkPhase GetPhase() const { return State.Phase; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Shark") ACH_Prisoner* GetPrey() const { return State.Prey; }

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	/** The middle of its body in the water, turned the way it swims; the mesh leans and dives round it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Base;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Body;
	/** Across its jaws: the seat of the one it has caught */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Jaws;

	UPROPERTY(ReplicatedUsing = OnRep_State) FOpenSeaSharkState State;
	UPROPERTY(Replicated) FOpenSeaSharkWord Word;
	UFUNCTION() void OnRep_State();

private:
	double ServerNow() const;

	// ---- server ----
	void ServerTick(double Now, float Dt);
	FOpenSeaLook LookAtHim(float Dt);
	void SetPhase(EOpenSeaSharkPhase Phase, double Now);
	/** He is in its jaws: his hands are emptied, and he cannot swim any more */
	void Catch(ACH_Prisoner& Prey);
	/** ... and wakes up in the dorm */
	void LetGo();

	FOpenSeaRules Rules;
	FOpenSeaCourse Course;
	float Depth = 500.f;
	float DryFor = 0.f;
	float Shore = 0.f;
	float Homeward = 0.f;
	float ShoreAge = 0.f;
	FVector2D Out = FVector2D(1.0, 0.0);

	// ---- every machine ----
	float SurfaceZ = 65.f;
	void ShowPhase();
	void FollowTheWord(double Now, float Dt);
	/** How the body lies in the water, and the seat in its jaws with it */
	void PoseBody(double Now, float Dt);
	FVector MouthAt() const;
	void Draw(double Now, float Dt);
	/** Only on the screen of the one it is after: the beat, the trembling view, the way into its mouth and the dark */
	void DrawForHim(double Now, float Dt);
	void SplashAt(const FVector& At, float Big) const;
	void LeaveFoam(float Dt);

	struct FPuff
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		TObjectPtr<UMaterialInstanceDynamic> Skin;
		float Age = -1.f;
	};
	TArray<FPuff> Foam;
	FVector LastFoam = FVector::ZeroVector;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> FoamMesh;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FoamMaterial;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> Skins;

	int32 ShownPhase = -1;
	bool bShown = false;
	bool bFinOut = false;
	bool bSnapped = false;
	bool bDark = false;
	float Jaw = 0.f;
	float Lean = 0.f;
	float Nose = 0.f;
	double Stroke = 0.0;
	double NextBeat = 0.0;
	bool bSecondBeat = false;
	bool bTicksAfterHim = false;
	FVector EyeFrom = FVector::ZeroVector;
};
