#pragma once

#include "CoreMinimal.h"

struct FReferenceSkeleton;
class USkeletalMesh;
enum class ERYHandPose : uint8;

/** G-167: what the fingers do: one pose, or something between two neighbours of a row (handles and balls, by their thickness) */
struct FRYFingers
{
	ERYHandPose Pose = static_cast<ERYHandPose>(0);
	ERYHandPose Next = static_cast<ERYHandPose>(0);
	float Mix = 0.f; // 0 = Pose, 1 = Next
	/** G-353: only this finger goes to Next (1 the index .. 4 the little one), the others keep Pose; below 0: all of them */
	int32 Only = INDEX_NONE;

	FRYFingers() = default;
	FRYFingers(ERYHandPose Only) : Pose(Only), Next(Only) {}
	FRYFingers(ERYHandPose From, ERYHandPose To, float InMix) : Pose(From), Next(To), Mix(InMix) {}
	bool IsSameKind(const FRYFingers& Other) const { return Pose == Other.Pose && Next == Other.Next && Only == Other.Only; }
};

/** G-353: a hand at something it plays: the thing's own frame where the hand has it (+Z towards the thumb, +X its front) and the fingers. The own view
 *  (URYFirstPersonHands::HoldSmall) and the body everybody sees (FRYAnimInputs::PlayAt) lay the same hand */
struct FRYHandAt
{
	FTransform Thing;
	FRYFingers Fingers;
};

/**
 * G-55: the arithmetic of the prisoner's hands, without any component: finger poses, the two-bone arm and where a hand
 * has to be to hold something. All of it works on the joints of the mesh's own reference pose in component space (cm;
 * the body faces +Y, its left is +X, up is +Z), so a mesh with other finger lengths needs no new numbers here.
 *
 * "Turn" is a rotation from the reference pose: a bone's rotation is Turn * its reference rotation.
 */
struct ROCKETYARD_API FRYHandRig
{
	static constexpr int32 Left = 0;
	static constexpr int32 Right = 1;
	static constexpr int32 NumFingers = 5;
	static constexpr int32 NumTurns = NumFingers * 3;

	struct FSide
	{
		int32 Shoulder = INDEX_NONE; // optional
		int32 Arm = INDEX_NONE;
		int32 ForeArm = INDEX_NONE;
		int32 Hand = INDEX_NONE;
		int32 Finger[NumFingers][4]; // the fourth one (the tip) is optional
		FVector Fingers = FVector::ForwardVector; // which way the fingers point in the reference pose
		FVector Palm = FVector::DownVector;       // which way the palm looks in the reference pose
		double UpperLength = 0.0;
		double LowerLength = 0.0;
	};

	TArray<FTransform> Ref; // reference pose, component space
	TArray<int32> Parent;
	FSide Sides[2];

	/** false when a bone of the arms or fingers is missing */
	bool Init(const FReferenceSkeleton& Skeleton);
	bool IsValid() const { return Ref.Num() > 0; }
	double Reach(int32 Side) const { return Sides[Side].UpperLength + Sides[Side].LowerLength; }

	// ---- pose data
	static FQuat PoseTurn(int32 Side, const FRYFingers& Fingers, int32 Index);
	/** Where a held thing sits, from the wrist joint, in reference axes; its axis towards the thumb */
	static FVector HoldCentre(int32 Side, const FRYFingers& Fingers);
	static FVector HoldAxis(int32 Side, const FRYFingers& Fingers);
	/** G-167: closed round a handle of this radius (cm); against the side of a ball of this radius (very big: a wall); round the edge of a board this thick */
	static FRYFingers RoundHandle(double Radius);
	static FRYFingers OnBall(double Radius);
	static FRYFingers RoundBoard(double Thickness);

	// ---- turns of a whole hand; the wanted directions may be in any axes, the turn leads from reference axes to those
	/** The fingers point exactly along Fingers, the palm looks as much as possible along Palm */
	FQuat TurnByFingers(int32 Side, const FVector& Fingers, const FVector& Palm) const;
	/** The palm looks exactly along Palm */
	FQuat TurnByPalm(int32 Side, const FVector& Palm, const FVector& Fingers) const;
	/** G-167: the palm of a pose that lies on something (a ball, a wall, a board, cards) looks exactly along Palm, the fingers as much as possible along Fingers */
	static FQuat TurnLying(int32 Side, const FRYFingers& Hold, const FVector& Palm, const FVector& Fingers);
	/** The fist closes round a shaft: Shaft runs towards the thumb, the fingers point as much as possible along Fingers.
	 *  When the two are nearly the same direction the fingers lead, so that the hand never spins. */
	FQuat TurnOnShaft(int32 Side, const FRYFingers& Hold, const FVector& Shaft, const FVector& Fingers) const;

	/** G-353: how far the tip of a finger lies from the middle of the held thing, along its axis to the thumb (cm) */
	double TipAlong(int32 Side, const FRYFingers& Hold, int32 Finger) const;

	/** G-126: the turn of the hand that holds a small thing in Pose, when the thing itself is turned like this (+Z its axis, +X its front) */
	static FQuat TurnHolding(int32 Side, ERYHandPose Pose, const FQuat& Thing);

	// ---- writing bones (component space). Turn and Wrist: the hand in component space
	void PoseHand(int32 Side, const FQuat* Turns, const FQuat& Turn, const FVector& Wrist, TArray<FTransform>& Bones) const;

	/** G-167: how far he sees to the side and down (tangents of half the view): no arm may end in there. Until somebody tells: 110 degrees at 16:9, and higher, for 4:3 */
	double ViewWide = 1.43;
	double ViewHigh = 0.8;

	/** G-167: an arm behind a hand that is already in its place. Nobody sees where it begins, so the hand leads and the shoulder gives way */
	struct FArm
	{
		FVector Shoulder = FVector::ZeroVector;
		FVector Elbow = FVector::ZeroVector;
		double Longer = 1.0; // the upper arm, where only a longer one leads out of the view
	};
	/** In view axes (x forward, z up, the eye at zero): the forearm comes from the elbow of an arm between Anchor and Wrist, bent towards Pole, but it never breaks the
	 *  wrist (Fingers: which way they point); the upper arm runs towards Anchor and leaves the view before the mesh is cut off */
	FArm LayArm(int32 Side, const FVector& Wrist, const FVector& Fingers, const FVector& Anchor, const FVector& Pole) const;
	/** Any axes. Both bones roll with the hand (Turn), so that neither the wrist nor the elbow is wrung out; what is left over ends in the shoulder, which is never seen */
	void PoseArm(int32 Side, const FArm& Arm, const FVector& Wrist, const FQuat& Turn, TArray<FTransform>& Bones) const;
	/** How much of an arm's cut end (view axes) reaches into the view, cm; 0 or less: nothing */
	double CutEndSeen(int32 Side, const FVector& Elbow, const FVector& ToShoulder, double Longer = 1.0) const;

	/** The grip frame of a hand of a body, relative to its bone RightHand / LeftHand (+Z towards the thumb, +X along the fingers).
	 *  false: this body still has the old finger bones. */
	static bool BodyGrip(const USkeletalMesh* Mesh, FTransform& OutGrip, int32 Side = Right);
	/** G-126: the same for a small thing with a pose of its own: its place between the fingers, +Z along its axis, +X its front */
	static bool BodyHold(const USkeletalMesh* Mesh, int32 Side, ERYHandPose Pose, FTransform& OutHold);
};
