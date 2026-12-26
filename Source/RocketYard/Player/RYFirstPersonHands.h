#pragma once

#include "CoreMinimal.h"
#include "Components/PoseableMeshComponent.h"
#include "Core/InteractableInterface.h"
#include "Player/RYHandRig.h"
#include "RYFirstPersonHands.generated.h"

class ACH_Prisoner;
class URYFirstPersonSleeve;
struct FRYSeatGrips;

/** G-55: where the tool is held right now, everything in camera space (cm) */
struct FRYToolHold
{
	FVector Grip = FVector::ZeroVector;      // the point of the handle in the right fist
	FVector Shaft = FVector::UpVector;       // along the handle, towards the tool's head (the thumb's side)
	FVector Elbow = FVector::ZeroVector;     // the right forearm comes from here
	FVector OtherGrip = FVector::ZeroVector; // the left hand: further up the handle, or the knob of the reel's crank
	FVector OtherAxis = FVector::UpVector;
	FVector OtherElbow = FVector::ZeroVector;
	/** G-167: how far the fingers close (FRYHandRig::RoundHandle), and how many degrees each fist sits turned about the handle: the back of the hand up, the wrist a little raised */
	FRYFingers Fingers, OtherFingers;
	float Roll = 0.f, OtherRoll = 0.f;
	/** Only the right hand holds it; the left one is free */
	bool bOneHand = false;
	float HandScale = 1.f;                   // tools are drawn small and near; the hands have to be as small
};

/** G-73: a mine cart under both hands, in the world, as this machine shows it (UCOMP_PrisonerTools works it out) */
struct FRYPushGrip
{
	/** Left and right hand: the outer upper edge of the tub's end wall, or of the end beam when the tub is away */
	FVector Edge[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector Into = FVector::ForwardVector;
	/** 0 = the hand leans on it, 1 = it is in the air on its way to a new place along the edge */
	float Lift[2] = { 0.f, 0.f };
	float Effort = 0.f;
	/** 1 = the cart runs by itself, the hands only lie on it */
	float Loose = 0.f;
	/** The steps: two of them in 2 pi, and 0 standing .. 1 walking */
	float Phase = 0.f;
	float Pace = 0.f;
	bool bTub = true;
};

/** G-181: a wriggling fish held upright with both hands, and the hand that slaps it meanwhile; camera space (cm) */
struct FRYFishGrip
{
	/** The place between the two hands, and which way its head is from there */
	FVector Grip = FVector::ZeroVector;
	FVector Along = FVector::UpVector;
	/** How thick it is there; a very thick one keeps the hands this far from its middle */
	double Radius = 4.0;
	double Apart = 0.0;
	/** FRYHandRig::Left, Right, or none: the middle of its palm, where it looks and where the fingers point. Weight 0 = it still holds the fish */
	int32 SlapSide = INDEX_NONE;
	FVector SlapAt = FVector::ZeroVector;
	FVector SlapPalm = FVector::RightVector;
	FVector SlapFingers = FVector::UpVector;
	float SlapWeight = 0.f;
};

/**
 * G-55: the two living hands of the own first-person view.
 *
 * Only looks: nothing here is replicated and nothing waits for it. The tools component calls UpdateHands once per frame,
 * after it has moved the tool, and only on the machine that looks through this prisoner's eyes; other pawns never pay
 * for it and the component itself never ticks.
 *
 * "Hand space" is camera space divided by the size of the hands. The picture of something at the camera's own place does not
 * depend on its scale, so the size can change with what is held (a tool drawn at a third of its size, a real ball)
 * without anybody seeing it.
 */
UCLASS(ClassGroup = (RocketYard))
class ROCKETYARD_API URYFirstPersonHands : public UPoseableMeshComponent
{
	GENERATED_BODY()

public:
	URYFirstPersonHands(const FObjectInitializer& ObjectInitializer);

	/** The hand mesh is there and has all bones. Without it the old static arms stay in use. */
	bool IsUsable() const { return Rig.IsValid(); }

	/** Another arm mesh with the bones of the prisoner's skeleton */
	void SetHandMesh(USkeletalMesh* Mesh);

	/** G-161: the sleeves of what he wears, a mesh of its own over the arms; null = bare arms */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Hands")
	void SetSleeve(USkeletalMesh* Mesh);
	URYFirstPersonSleeve* GetSleeve() const { return Sleeve; }

	/** G-161: morph targets of arms and sleeves (Fat, Thin, Bulk) */
	void SetShapes(const TMap<FName, float>& InShapes);

	/** Once per frame, after the tool has moved. Tool: null = none in the hand */
	void UpdateHands(float DeltaSeconds, bool bOwnView, const FRYToolHold* Tool, const FRYPushGrip* Push = nullptr, const FRYSeatGrips* Seat = nullptr);

	/** Something big is held between both hands: called every frame by the thing itself, ends when the calls end.
	 *  InView: its middle and turn relative to the eye; HalfSize along its own axes. G-148: Size: the thing is drawn this small and as much nearer
	 *  (close to a wall: the picture stays the same), InView and HalfSize are still those of the real one. G-167: bRound: it is a ball */
	void HoldBetweenHands(const FTransform& InView, const FVector& HalfSize, float Size = 1.f, bool bRound = false);

	/** G-148: in the picture of the one who holds it, a thing goes before his hands, which close round where it is in this frame. Prisoner null: after the bodies,
	 *  as always. BeforeHandsOf: kept by the thing, for this function only */
	static void TickBeforeHandsOf(AActor& Thing, TWeakObjectPtr<ACH_Prisoner>& BeforeHandsOf, ACH_Prisoner* Prisoner);

	/** G-08: a fan of cards in the left hand, the right one stays free. Called every frame by the table, ends when the calls end.
	 *  Fan, relative to the eye: the point the cards turn about, x up along the middle card, z out of its face.
	 *  Up: from there to where the fingers hold them. Shoulder: relative to the eye. Works on a seat too. */
	void HoldCards(const FTransform& Fan, float Up, const FVector& Shoulder);

	/** G-100, every frame while it is so, seated or not: the right fist closes round something of real size: a glass, notes. In the
	 *  view (x forward, z up), its origin where the fist closes, its z towards the thumb.
	 *  G-148: Size: the hands are drawn this small and as much nearer, see HoldBetweenHands. bSteady: the free hand does not trail behind a turning view.
	 *  G-167: Radius: how thick it is where the fingers close round it (cm) */
	void HoldInFist(const FTransform& InView, float Size = 1.f, bool bSteady = false, float Radius = 1.6f);

	/** G-126, the same for something small in either hand (FRYHandRig::Left, Right) with a finger pose of its own: a cigarette, a lighter.
	 *  InView: +Z along it, +X its front; the hand turns with it. G-206: bAlone: also at a station and with his hands up, only this one hand */
	void HoldSmall(int32 Side, ERYHandPose Pose, const FTransform& InView, bool bAlone = false);

	/** G-181, every frame while he holds a wriggling fish */
	void HoldFish(const FRYFishGrip& Holds);

	/** G-188, every frame while he bounces a ball: the right palm lies on it, the left hand is free. Relative to the eye: the middle of the palm,
	 *  where it looks and where the fingers point */
	void HoldBounce(const FVector& At, const FVector& Palm, const FVector& Fingers);

	/** G-210, every frame while he looks at something he can choose: the right forefinger points at it (world) and glides after it. Whatever he holds comes first */
	void PointAt(const FVector& At);
	/** The wrist and the turn (reference axes to view axes) of a right hand whose forefinger points straight at Target: its tip is Far from the eye and Beside the line
	 *  of sight. All of it in one space, the eye at zero */
	static void LayPointer(const FRYHandRig& Arms, const FVector& Target, const FVector& Beside, double Far, FVector& OutWrist, FQuat& OutTurn);

	/** One short movement towards a point in the world (clamped to the arm's reach). Starts at once, only on this screen;
	 *  it never delays or decides anything. OnlySide: 0 = the left hand, 1 = the right one; below 0 it takes the free one */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Hands")
	void PlayGesture(ERYHandGesture Gesture, FVector WorldTarget, int32 OnlySide = -1);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Hands")
	bool IsGesturing() const { return Hands[0].Gesture != ERYHandGesture::None || Hands[1].Gesture != ERYHandGesture::None; }

	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;

protected:
	/** Size of the empty hands: small and near, so that they do not stick in walls (the picture is the same at any size) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands", meta = (ClampMin = "0.1", ClampMax = "1.5"))
	float EmptyHandScale = 0.55f;

	// ---- empty hands; hand space, right hand (the left one is the mirror image). x forward, y right, z up
	/** G-167: the wrist of a hand that hangs down: out of the view, like the hands of anybody who stands still and looks ahead */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector RestWrist = FVector(28.0, 31.0, -46.0);

	/** The middle of the swing, walking and running: in the lower corners, up into the view when the hand is in front */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector WalkWrist = FVector(30.0, 30.5, -29.5);

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector RunWrist = FVector(33.0, 26.5, -25.0);

	/** In the air: arms a little out, for the balance */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector AirWrist = FVector(34.0, 34.0, -24.0);

	/** Size of the swing (forward, sideways, up) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector WalkSwing = FVector(8.0, 1.5, 6.5);

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector RunSwing = FVector(9.0, 4.0, 9.5);

	/** Distance for one swing of both arms, walking and running (cm), until the feet of his own body have shown their own */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector2D StrideLength = FVector2D(240.0, 364.0);

	/** Where the arm of an empty hand comes from (hand space) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector RestAnchor = FVector(-18.0, 34.0, -46.0);

	/** Full walk and full run (cm/s) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector2D WalkRunSpeed = FVector2D(300.0, 600.0);

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	float BreathSize = 0.45f;

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	float LandingDip = 0.09f;

	/** How far the hands lag behind a fast look (cm per degree) and at most */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Empty")
	FVector2D LookLag = FVector2D(0.5, 3.0);

	// ---- the arm
	/** Where the right shoulder is when the hand is near (hand space) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Arm")
	FVector ShoulderAnchor = FVector(0.0, 32.0, -62.0);

	/** Which way the right elbow points (camera axes) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Arm")
	FVector ElbowPole = FVector(-0.25, 0.6, -0.8);

	// ---- blending
	/** How fast a hand settles after a change of what it does (1/s) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Blend", meta = (ClampMin = "1.0"))
	float SettleRate = 15.f;

	/** How fast the fingers close and open (1/s), and how much later each next finger starts (s) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Blend", meta = (ClampMin = "1.0"))
	float FingerRate = 26.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Blend", meta = (ClampMin = "0.0", ClampMax = "0.1"))
	float FingerDelay = 0.014f;

	// ---- gestures
	/** Nearest and furthest point a gesture touches (hand space, cm from the eye) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Gesture")
	FVector2D GestureReach = FVector2D(30.0, 66.0);

	/** Where the right shoulder is while the hand reaches (hand space) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Gesture")
	FVector GestureAnchor = FVector(-22.0, 34.0, -42.0);

	/** The same for a punch: from the shoulder straight behind the fist, or the wrist breaks */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Gesture")
	FVector PunchAnchor = FVector(-44.0, 20.0, -52.0);

	/** How much the fingers of a reaching hand point up */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Gesture")
	float GestureRise = 0.58f;

	// ---- the pointing finger (G-210); hand space
	/** How far from the eye its tip is, how far beside the line to the thing (so that it does not cover it), and how fast it glides to the next one (1/s) */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Point")
	float PointReach = 56.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Point")
	FVector PointBeside = FVector(0.0, 6.0, -10.0);

	UPROPERTY(EditDefaultsOnly, Category = "Hands|Point", meta = (ClampMin = "1.0"))
	float PointSpeed = 10.f;

	// ---- things between both hands (G-167)
	/** Where the arms come from that carry something */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Carry")
	FVector HeldAnchor = FVector(-4.0, 31.0, -58.0);

	/** Something no bigger than twice this lies in both hollow hands */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Carry")
	float InPalms = 8.5f;

	/** Something no thicker than twice this lies on the fingers, the thumbs on top */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Carry")
	float FlatThing = 4.5f;

	/** Something wider than twice this is not taken at its ends */
	UPROPERTY(EditDefaultsOnly, Category = "Hands|Carry")
	float WidestGrip = 38.f;

private:
	enum class EMode : uint8 { Hidden, Empty, Tool, Between, Prop, Swim, Push, Cards, Seat, Fish, Bounce, Point };

	UPROPERTY(Transient)
	TObjectPtr<URYFirstPersonSleeve> Sleeve;

	TMap<FName, float> Shapes;

	/** Where a hand belongs: hand space, view axes */
	struct FGoal
	{
		EMode Mode = EMode::Hidden;
		FRYFingers Fingers;
		FVector Wrist = FVector::ZeroVector;
		FQuat Turn = FQuat::Identity; // reference axes -> view axes
		FVector Anchor = FVector::ZeroVector;
		FVector Pole = FVector::ZeroVector; // where the elbow points; zero = ElbowPole
		bool bAgain = false;                // the same mode, but the thing it holds has jumped
	};

	/** Something between both hands, view axes */
	struct FHeld
	{
		FTransform InView; // x about ahead, y about to the right, z about up, whichever of its own axes these are
		FVector Half = FVector::ZeroVector;
		bool bRound = false;
	};

	struct FHand
	{
		EMode Mode = EMode::Hidden;
		// The way from the goal to where the hand was when the goal jumped; dies away
		FVector OffPos = FVector::ZeroVector;
		FVector OffPosSpeed = FVector::ZeroVector;
		FVector OffTurn = FVector::ZeroVector; // rotation vector
		FVector OffTurnSpeed = FVector::ZeroVector;
		FVector BasePos = FVector::ZeroVector; // last frame, without the gesture
		FQuat BaseTurn = FQuat::Identity;
		FVector Pos = FVector::ZeroVector;     // last frame, as shown
		FQuat Turn = FQuat::Identity;

		FRYFingers Fingers;
		float PoseTime = 10.f;
		FQuat From[FRYHandRig::NumTurns];
		FQuat Now[FRYHandRig::NumTurns];

		ERYHandGesture Gesture = ERYHandGesture::None;
		float GestureTime = 0.f;
		float GestureWeight = 0.f;
		FVector GestureTarget = FVector::ZeroVector; // world
		bool bFromHere = false;                      // a new gesture broke into an old one

		FVector ArmAnchor = FVector::ZeroVector; // last frame; the way from the goal's dies away like OffPos
		FVector ArmAnchorOff = FVector::ZeroVector;
		FVector ArmPole = FVector::ZeroVector;
		FVector ArmPoleOff = FVector::ZeroVector;

		// G-73, on a cart
		FVector PushRel = FVector::ZeroVector;   // the edge, seen from the eye
		float PushTime = 0.f;
		float PushRock = 0.f;                    // degrees the hand has rolled over the edge
		float PushDig = 0.f;
		float PushBeam = 0.f;                    // 0 = the tub's thin rim, 1 = the wide end beam
		float PushClose[FRYHandRig::NumFingers] = { 0.f, 0.f, 0.f, 0.f, 0.f };
	};

	ACH_Prisoner* Prisoner() const;
	FTransform View() const;
	/** Where the arm of an empty hand is in its swing: 0 going forward past the hip, pi/2 furthest ahead */
	double SwingPhase(int32 Side) const { return StridePhase + (Side == FRYHandRig::Left ? UE_DOUBLE_PI : 0.0); }
	void Hide();
	void SetHandScale(float Scale);
	/** What is between both hands; false = nothing */
	bool FindHeldThing(FHeld& Out);
	FGoal ToolGoal(int32 Side, const FRYToolHold& Tool) const;
	FGoal BetweenGoal(int32 Side, const FHeld& Thing) const;
	FGoal PropGoal(const FTransform& InView, float Radius) const;
	FGoal SmallGoal(int32 Side) const;
	FGoal EmptyGoal(int32 Side) const;
	FGoal SwimGoal(int32 Side) const;
	FGoal CardsGoal() const;
	/** G-181: both hands closed round the fish, one above the other */
	FGoal FishGoal(int32 Side) const;
	/** ... and the one that slaps. Returns what its fingers should do */
	FRYFingers ApplySlap(int32 Side, const FRYFingers& Fingers);
	/** G-102: on the steering wheel, the handle or the rail, at their real place; without one the hand rests beside the hip */
	FGoal SeatGoal(int32 Side, const FRYSeatGrips& Grips, const FTransform& Eye) const;
	/** G-73: the palm against the outer side of the edge, the fingers over it. Fixed to the cart, not to the view. */
	FGoal PushGoal(int32 Side, const FRYPushGrip& Push, const FTransform& Eye, float DeltaSeconds);
	/** He looks so far away from the cart that his hands let go of it */
	bool LooksAwayFrom(const FVector& Into, const FTransform& Eye);
	/** The turn of a finger bone in the pose the hand should have now */
	FQuat FingerGoal(int32 Side, int32 Index) const;
	void UpdateBody(float DeltaSeconds);
	/** G-167: the arms swing in time with the feet of his own body, which he hears but does not see */
	void UpdateStride(float Speed, float DeltaSeconds);
	void ApplyGoal(int32 Side, const FGoal& Goal, float DeltaSeconds);
	/** Moves Pos and Turn towards the thing touched; returns what the fingers should do */
	FRYFingers ApplyGesture(int32 Side, const FRYFingers& Fingers, float DeltaSeconds);
	void SetPose(FHand& Hand, const FRYFingers& Fingers);
	void BlendFingers(int32 Side, float DeltaSeconds);
	void WriteBones(const FVector (&Anchors)[2]);

	FVector BounceAt = FVector::ZeroVector; // G-188
	FVector BouncePalm = FVector::DownVector;
	FVector BounceFingers = FVector::ForwardVector;
	uint64 BounceFrame = 0;

	FGoal PointGoal(float DeltaSeconds); // G-210
	FVector PointTarget = FVector::ZeroVector; // world
	FVector PointNow = FVector::ZeroVector;
	uint64 PointFrame = 0;

	FRYFishGrip FishGrip; // G-181
	uint64 FishFrame = 0;

	FTransform CardsFan;
	FVector CardsShoulder = FVector::ZeroVector;
	uint64 CardsFrame = 0;
	FTransform FistInView; // G-100
	uint64 FistFrame = 0;
	float FistSize = 1.f;
	float FistRadius = 1.6f;
	bool bFistSteady = false;
	struct FSmall
	{
		FTransform InView;
		ERYHandPose Pose = static_cast<ERYHandPose>(0);
		uint64 Frame = 0;
		bool bAlone = false;
	};
	FSmall Small[2]; // G-126

	FRYHandRig Rig;
	TArray<FTransform> Bones; // component space, kept to spare an allocation per frame
	FHand Hands[2];
	float HandScale = 1.f;
	bool bPushAway = false;

	// The body's movement (empty hands)
	float Clock = 0.f;
	float StridePhase = 0.f;
	float StrideFix = 0.f;    // what is still missing to the beat of the feet
	float Stride = 0.f;       // cm for two steps, as the feet make them; 0 = not known yet
	float StepWay = 0.f;      // cm since the last footfall
	int32 LastPlants = 0;
	float Walk = 0.f;
	float Run = 0.f;
	float Air = 0.f;
	float FallSpeed = 0.f;
	bool bWasInAir = false;
	FVector Dip = FVector::ZeroVector;
	FVector DipSpeed = FVector::ZeroVector;
	FVector Lag = FVector::ZeroVector;
	FRotator LastLook = FRotator::ZeroRotator;

	// HoldBetweenHands
	FTransform HeldInView = FTransform::Identity;
	FVector HeldHalf = FVector::ZeroVector;
	bool bHeldRound = false;
	float HeldSize = 1.f;
	uint64 HeldFrame = 0;
	// Size of an ordinary carried actor, measured once
	TWeakObjectPtr<AActor> MeasuredActor;
	FBox MeasuredBox = FBox(ForceInit);

	friend class FRYHandsTest;
};

/** G-161: the sleeves on the own arms. Has their bones and does what they do; never ticks */
UCLASS()
class ROCKETYARD_API URYFirstPersonSleeve : public UPoseableMeshComponent
{
	GENERATED_BODY()

public:
	URYFirstPersonSleeve(const FObjectInitializer& ObjectInitializer);

	/** Takes over the bones, and who may see the arms */
	void Follow(const URYFirstPersonHands& Arms);

	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;
};
