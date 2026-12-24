#include "Player/RYHandRig.h"

#include "Engine/SkeletalMesh.h"
#include "Player/RYHandPoses.h"
#include "ReferenceSkeleton.h"

namespace RYHandRigLocal
{
	/** Wrist to first joint of the middle finger against the forearm: 0.62 on the hands of G-55, 0.85 on the old ones */
	constexpr double NewHandPart = 0.74;

	FVector Vec(const float (&V)[3])
	{
		return FVector(V[0], V[1], V[2]);
	}

	const FRYHandPoseData& Data(int32 Side, ERYHandPose Pose)
	{
		return GRYHandPoses[Side][FMath::Clamp(static_cast<int32>(Pose), 0, static_cast<int32>(ERYHandPose::Count) - 1)];
	}

	FQuat BasisXZ(const FVector& X, const FVector& Z)
	{
		return FRotationMatrix::MakeFromXZ(X, Z).ToQuat();
	}

	FQuat BasisZX(const FVector& Z, const FVector& X)
	{
		return FRotationMatrix::MakeFromZX(Z, X).ToQuat();
	}
}

using namespace RYHandRigLocal;

bool FRYHandRig::Init(const FReferenceSkeleton& Skeleton)
{
	Ref.Reset();
	Parent.Reset();
	const TArray<FTransform>& Local = Skeleton.GetRefBonePose();
	TArray<FTransform> Space;
	Space.Reserve(Local.Num());
	for (int32 i = 0; i < Local.Num(); ++i)
	{
		const int32 Up = Skeleton.GetParentIndex(i);
		Parent.Add(Up);
		Space.Add(Up == INDEX_NONE ? Local[i] : Local[i] * Space[Up]);
	}

	static const TCHAR* SideNames[2] = { TEXT("Left"), TEXT("Right") };
	static const TCHAR* FingerNames[NumFingers] = { TEXT("Thumb"), TEXT("Index"), TEXT("Middle"), TEXT("Ring"), TEXT("Pinky") };
	for (int32 s = 0; s < 2; ++s)
	{
		FSide& Side = Sides[s];
		const FString Name(SideNames[s]);
		Side.Shoulder = Skeleton.FindBoneIndex(FName(*(Name + TEXT("Shoulder"))));
		Side.Arm = Skeleton.FindBoneIndex(FName(*(Name + TEXT("Arm"))));
		Side.ForeArm = Skeleton.FindBoneIndex(FName(*(Name + TEXT("ForeArm"))));
		Side.Hand = Skeleton.FindBoneIndex(FName(*(Name + TEXT("Hand"))));
		if (Side.Arm == INDEX_NONE || Side.ForeArm == INDEX_NONE || Side.Hand == INDEX_NONE)
		{
			return false;
		}
		for (int32 f = 0; f < NumFingers; ++f)
		{
			for (int32 i = 0; i < 4; ++i)
			{
				Side.Finger[f][i] = Skeleton.FindBoneIndex(FName(*FString::Printf(TEXT("%sHand%s%d"), SideNames[s], FingerNames[f], i + 1)));
				if (i < 3 && Side.Finger[f][i] == INDEX_NONE)
				{
					return false;
				}
			}
		}
		const FVector Wrist = Space[Side.Hand].GetLocation();
		Side.UpperLength = FVector::Dist(Space[Side.Arm].GetLocation(), Space[Side.ForeArm].GetLocation());
		Side.LowerLength = FVector::Dist(Space[Side.ForeArm].GetLocation(), Wrist);
		Side.Fingers = (Space[Side.Finger[2][0]].GetLocation() - Wrist).GetSafeNormal();
		// Arms out to the sides, the thumbs in front (+Y), the backs of the hands up
		Side.Palm = (s == Right ? FVector::CrossProduct(Side.Fingers, FVector::YAxisVector) : FVector::CrossProduct(FVector::YAxisVector, Side.Fingers)).GetSafeNormal();
		if (Side.UpperLength < 1.0 || Side.LowerLength < 1.0 || Side.Fingers.IsNearlyZero() || Side.Palm.IsNearlyZero())
		{
			return false;
		}
	}
	Ref = MoveTemp(Space);
	return true;
}

FQuat FRYHandRig::PoseTurn(int32 Side, ERYHandPose Pose, int32 Index)
{
	const float (&Q)[4] = Data(Side, Pose).Finger[Index];
	return FQuat(Q[0], Q[1], Q[2], Q[3]).GetNormalized();
}

FVector FRYHandRig::HoldCentre(int32 Side, ERYHandPose Pose)
{
	return Vec(Data(Side, Pose).HoldCentre);
}

FVector FRYHandRig::HoldAxis(int32 Side, ERYHandPose Pose)
{
	return Vec(Data(Side, Pose).HoldAxis);
}

FQuat FRYHandRig::TurnByFingers(int32 Side, const FVector& Fingers, const FVector& Palm) const
{
	const FSide& S = Sides[Side];
	return (BasisXZ(Fingers, Palm) * BasisXZ(S.Fingers, S.Palm).Inverse()).GetNormalized();
}

FQuat FRYHandRig::TurnByPalm(int32 Side, const FVector& Palm, const FVector& Fingers) const
{
	const FSide& S = Sides[Side];
	return (BasisZX(Palm, Fingers) * BasisZX(S.Palm, S.Fingers).Inverse()).GetNormalized();
}

FQuat FRYHandRig::TurnOnShaft(int32 Side, ERYHandPose Pose, const FVector& Shaft, const FVector& Fingers) const
{
	const FVector Axis = HoldAxis(Side, Pose);
	const FVector& Along = Sides[Side].Fingers;
	const FQuat ShaftLed = BasisZX(Shaft, Fingers) * BasisZX(Axis, Along).Inverse();
	const FQuat FingersLed = BasisXZ(Fingers, Shaft) * BasisXZ(Along, Axis).Inverse();
	const float Same = FMath::Abs(static_cast<float>(FVector::DotProduct(Shaft.GetSafeNormal(), Fingers.GetSafeNormal())));
	return FQuat::Slerp(ShaftLed, FingersLed, FMath::SmoothStep(0.55f, 0.9f, Same)).GetNormalized();
}

FQuat FRYHandRig::TurnHolding(int32 Side, ERYHandPose Pose, const FQuat& Thing)
{
	const FRYHandPoseData& D = Data(Side, Pose);
	return (Thing * BasisZX(Vec(D.HoldAxis), Vec(D.HoldOut)).Inverse()).GetNormalized();
}

void FRYHandRig::PoseHand(int32 Side, const FQuat* Turns, const FQuat& Turn, const FVector& Wrist, TArray<FTransform>& Bones) const
{
	const FSide& S = Sides[Side];
	const FVector RefWrist = Ref[S.Hand].GetLocation();
	Bones[S.Hand] = FTransform(Turn * Ref[S.Hand].GetRotation(), Wrist, Ref[S.Hand].GetScale3D());
	for (int32 f = 0; f < NumFingers; ++f)
	{
		FQuat Chain = FQuat::Identity;
		FVector At = Ref[S.Finger[f][0]].GetLocation();
		for (int32 i = 0; i < 4; ++i)
		{
			const int32 Bone = S.Finger[f][i];
			if (Bone == INDEX_NONE)
			{
				break;
			}
			if (i > 0)
			{
				At += Chain.RotateVector(Ref[Bone].GetLocation() - Ref[S.Finger[f][i - 1]].GetLocation());
			}
			if (i < 3)
			{
				Chain = Chain * Turns[f * 3 + i];
			}
			Bones[Bone] = FTransform((Turn * Chain * Ref[Bone].GetRotation()).GetNormalized(), Wrist + Turn.RotateVector(At - RefWrist), Ref[Bone].GetScale3D());
		}
	}
}

FVector FRYHandRig::PoseArm(int32 Side, const FVector& Shoulder, const FVector& Wrist, const FVector& Pole, const FQuat& Turn, float MaxStretch, TArray<FTransform>& Bones) const
{
	const FSide& S = Sides[Side];
	FVector Way = Wrist - Shoulder;
	double Far = Way.Size();
	if (Far < 1.0)
	{
		Way = FVector::YAxisVector;
		Far = 1.0;
	}
	else
	{
		Way /= Far;
	}
	const double Stretch = FMath::Clamp(Far / (0.99 * (S.UpperLength + S.LowerLength)), 1.0, static_cast<double>(FMath::Max(1.f, MaxStretch)));
	const double A = S.UpperLength * Stretch;
	const double B = S.LowerLength * Stretch;
	const double D = FMath::Clamp(Far, FMath::Abs(A - B) + 0.05, 0.995 * (A + B));
	const FVector Reached = Shoulder + Way * D;

	FVector Out = Pole - Way * FVector::DotProduct(Pole, Way);
	if (!Out.Normalize(1.e-4))
	{
		Out = FVector::VectorPlaneProject(FMath::Abs(Way.Z) < 0.9 ? FVector::DownVector : FVector::RightVector, Way).GetSafeNormal();
	}
	const double Along = (A * A - B * B + D * D) / (2.0 * D);
	const double Aside = FMath::Sqrt(FMath::Max(0.0, A * A - Along * Along));
	const FVector Elbow = Shoulder + Way * Along + Out * Aside;

	// In the reference pose the arms are straight out with the elbows to the back (-Y)
	const FVector RefUpper = (Ref[S.ForeArm].GetLocation() - Ref[S.Arm].GetLocation()).GetSafeNormal();
	const FVector RefLower = (Ref[S.Hand].GetLocation() - Ref[S.ForeArm].GetLocation()).GetSafeNormal();
	const FVector Upper = (Elbow - Shoulder).GetSafeNormal();
	const FVector Lower = (Reached - Elbow).GetSafeNormal();
	const FQuat UpperTurn = BasisXZ(Upper, Out) * BasisXZ(RefUpper, -FVector::YAxisVector).Inverse();
	const FQuat ElbowTurn = BasisXZ(Lower, Out) * BasisXZ(RefLower, -FVector::YAxisVector).Inverse();
	// The forearm rolls most of the way with the hand, so the sleeve is not wrung out at the wrist
	const FQuat WristTurn = FQuat::FindBetweenNormals(Turn.RotateVector(RefLower), Lower) * Turn;
	const FQuat LowerTurn = FQuat::Slerp(ElbowTurn, WristTurn, 0.6).GetNormalized();

	Bones[S.Arm] = FTransform((UpperTurn * Ref[S.Arm].GetRotation()).GetNormalized(), Shoulder, Ref[S.Arm].GetScale3D());
	Bones[S.ForeArm] = FTransform((LowerTurn * Ref[S.ForeArm].GetRotation()).GetNormalized(), Elbow, Ref[S.ForeArm].GetScale3D());
	if (S.Shoulder != INDEX_NONE)
	{
		Bones[S.Shoulder] = FTransform((UpperTurn * Ref[S.Shoulder].GetRotation()).GetNormalized(),
			Shoulder + UpperTurn.RotateVector(Ref[S.Shoulder].GetLocation() - Ref[S.Arm].GetLocation()), Ref[S.Shoulder].GetScale3D());
	}
	return Reached;
}

FVector FRYHandRig::PlaceShoulder(const FVector& Anchor, const FVector& Wrist, double ArmLength, double ViewTan, double Margin)
{
	const FVector Back = Anchor - Wrist;
	const double Far = Back.Size();
	const double Most = ArmLength * 0.93; // the elbow keeps a bend
	FVector At = Far > Most ? FVector(Wrist + Back * (Most / Far)) : Anchor;
	At.Z = FMath::Min(At.Z, -(FMath::Max(0.0, At.X) * ViewTan + Margin));
	return At;
}

bool FRYHandRig::BodyGrip(const USkeletalMesh* Mesh, FTransform& OutGrip, int32 Side)
{
	return BodyHold(Mesh, Side, ERYHandPose::Grip, OutGrip);
}

bool FRYHandRig::BodyHold(const USkeletalMesh* Mesh, int32 Side, ERYHandPose Pose, FTransform& OutHold)
{
	FRYHandRig Rig;
	if (!Mesh || !Rig.Init(Mesh->GetRefSkeleton()))
	{
		return false;
	}
	const FSide& L = Rig.Sides[Left];
	if (FVector::Dist(Rig.Ref[L.Hand].GetLocation(), Rig.Ref[L.Finger[2][0]].GetLocation()) > NewHandPart * L.LowerLength)
	{
		return false;
	}
	const FSide& S = Rig.Sides[Side];
	const FTransform Hand = Rig.Ref[S.Hand];
	// The poses of G-126 are made for one thing each and know where its front is
	const FVector Front = Pose >= ERYHandPose::Smoke ? Vec(Data(Side, Pose).HoldOut) : S.Fingers;
	const FTransform Hold(BasisZX(HoldAxis(Side, Pose), Front), Hand.GetLocation() + HoldCentre(Side, Pose));
	OutHold = Hold.GetRelativeTransform(Hand); // the bone's scale of 100 comes out as a scale of 0.01
	return true;
}
