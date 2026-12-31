#include "Player/RYHandRig.h"

#include "Engine/SkeletalMesh.h"
#include "Player/RYHandPoses.h"
#include "ReferenceSkeleton.h"

namespace RYHandRigLocal
{
	/** Wrist to first joint of the middle finger against the forearm: 0.62 on the hands of G-55, 0.85 on the old ones */
	constexpr double NewHandPart = 0.74;

	// ---- G-167: the own arms
	/** The arms of the own view are cut off half way up the upper arm (avatar_kit_g161.py, export_arms); a thick sleeve is this wide there (cm) */
	constexpr double CutAt = 0.5;
	constexpr double CutRadius = 8.5;

	/** Degrees a wrist bends freely, and how many more it gives before the forearm has to follow */
	constexpr double WristEasy = 26.0;
	constexpr double WristGives = 20.0;
	/** So much longer than it is the half seen upper arm becomes at most */
	constexpr double LongestUpper = 1.6;

	FVector Vec(const float (&V)[3])
	{
		return FVector(V[0], V[1], V[2]);
	}

	const FRYHandPoseData& Data(int32 Side, ERYHandPose Pose)
	{
		return GRYHandPoses[Side][FMath::Clamp(static_cast<int32>(Pose), 0, static_cast<int32>(ERYHandPose::Count) - 1)];
	}

	/** Between the two poses of a row whose things are next in size */
	FRYFingers InRow(ERYHandPose First, ERYHandPose Last, double Size)
	{
		int32 i = static_cast<int32>(First);
		while (i < static_cast<int32>(Last) && Size > Data(0, static_cast<ERYHandPose>(i + 1)).Size)
		{
			++i;
		}
		const ERYHandPose Low = static_cast<ERYHandPose>(i);
		const double From = Data(0, Low).Size;
		if (Low == Last || Size <= From)
		{
			return Low;
		}
		const ERYHandPose High = static_cast<ERYHandPose>(i + 1);
		return FRYFingers(Low, High, static_cast<float>((Size - From) / (Data(0, High).Size - From)));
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

FQuat FRYHandRig::PoseTurn(int32 Side, const FRYFingers& Fingers, int32 Index)
{
	const float (&Q)[4] = Data(Side, Fingers.Pose).Finger[Index];
	const FQuat Turn = FQuat(Q[0], Q[1], Q[2], Q[3]).GetNormalized();
	if (Fingers.Mix <= 0.f || Fingers.Next == Fingers.Pose || (Fingers.Only >= 0 && Fingers.Only != Index / 3))
	{
		return Turn;
	}
	const float (&N)[4] = Data(Side, Fingers.Next).Finger[Index];
	return FQuat::Slerp(Turn, FQuat(N[0], N[1], N[2], N[3]).GetNormalized(), Fingers.Mix).GetNormalized();
}

FVector FRYHandRig::HoldCentre(int32 Side, const FRYFingers& Fingers)
{
	return FMath::Lerp(Vec(Data(Side, Fingers.Pose).HoldCentre), Vec(Data(Side, Fingers.Next).HoldCentre), static_cast<double>(Fingers.Mix));
}

FVector FRYHandRig::HoldAxis(int32 Side, const FRYFingers& Fingers)
{
	return FMath::Lerp(Vec(Data(Side, Fingers.Pose).HoldAxis), Vec(Data(Side, Fingers.Next).HoldAxis), static_cast<double>(Fingers.Mix)).GetSafeNormal();
}

FRYFingers FRYHandRig::RoundHandle(double Radius)
{
	return InRow(ERYHandPose::Bar1, ERYHandPose::Bar8, Radius);
}

FRYFingers FRYHandRig::OnBall(double Radius)
{
	return InRow(ERYHandPose::Ball1, ERYHandPose::Wall, Radius);
}

FRYFingers FRYHandRig::RoundBoard(double Thickness)
{
	return InRow(ERYHandPose::Board1, ERYHandPose::Board2, Thickness);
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

FQuat FRYHandRig::TurnOnShaft(int32 Side, const FRYFingers& Hold, const FVector& Shaft, const FVector& Fingers) const
{
	const FVector Axis = HoldAxis(Side, Hold);
	const FVector& Along = Sides[Side].Fingers;
	const FQuat ShaftLed = BasisZX(Shaft, Fingers) * BasisZX(Axis, Along).Inverse();
	const FQuat FingersLed = BasisXZ(Fingers, Shaft) * BasisXZ(Along, Axis).Inverse();
	const float Same = FMath::Abs(static_cast<float>(FVector::DotProduct(Shaft.GetSafeNormal(), Fingers.GetSafeNormal())));
	return FQuat::Slerp(ShaftLed, FingersLed, FMath::SmoothStep(0.86f, 0.985f, Same)).GetNormalized();
}

FQuat FRYHandRig::TurnLying(int32 Side, const FRYFingers& Hold, const FVector& Palm, const FVector& Fingers)
{
	const FVector Along = FVector::VectorPlaneProject(Fingers, Palm).GetSafeNormal();
	return TurnHolding(Side, Hold.Pose, BasisZX(Side == Right ? FVector::CrossProduct(Palm, Along) : FVector::CrossProduct(Along, Palm), Along));
}

double FRYHandRig::TipAlong(int32 Side, const FRYFingers& Hold, int32 Finger) const
{
	const FSide& S = Sides[Side];
	FQuat Chain = FQuat::Identity;
	FVector At = Ref[S.Finger[Finger][0]].GetLocation() - Ref[S.Hand].GetLocation();
	for (int32 i = 1; i < 4 && S.Finger[Finger][i] != INDEX_NONE; ++i)
	{
		Chain = Chain * PoseTurn(Side, Hold, Finger * 3 + i - 1);
		At += Chain.RotateVector(Ref[S.Finger[Finger][i]].GetLocation() - Ref[S.Finger[Finger][i - 1]].GetLocation());
	}
	return (At - HoldCentre(Side, Hold)) | HoldAxis(Side, Hold);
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

double FRYHandRig::CutEndSeen(int32 Side, const FVector& Elbow, const FVector& ToShoulder, double Longer) const
{
	const FVector End = Elbow + ToShoulder * (Longer * Sides[Side].UpperLength * (1.0 - CutAt));
	const double Ahead = FMath::Max(0.0, End.X);
	// Outside by the lower edge, by one of the sides, or behind the eye
	return CutRadius - FMath::Max3((-End.Z - Ahead * ViewHigh) / FMath::Sqrt(1.0 + FMath::Square(ViewHigh)),
		(FMath::Abs(End.Y) - Ahead * ViewWide) / FMath::Sqrt(1.0 + FMath::Square(ViewWide)), -End.X);
}

FRYHandRig::FArm FRYHandRig::LayArm(int32 Side, const FVector& Wrist, const FVector& Fingers, const FVector& Anchor, const FVector& Pole) const
{
	const double Upper = Sides[Side].UpperLength, Lower = Sides[Side].LowerLength;
	FVector Way = Anchor - Wrist;
	const double Far = Way.Size();
	Way = Far > 1.0 ? Way / Far : FVector::DownVector;
	const double D = FMath::Clamp(Far, FMath::Abs(Upper - Lower) + 0.05, 0.93 * (Upper + Lower)); // the elbow keeps a bend
	FVector Out = Pole - Way * FVector::DotProduct(Pole, Way);
	if (!Out.Normalize(1.e-4))
	{
		Out = FVector::VectorPlaneProject(FMath::Abs(Way.Z) < 0.9 ? FVector::DownVector : FVector::RightVector, Way).GetSafeNormal();
	}
	const double Along = (Lower * Lower - Upper * Upper + D * D) / (2.0 * D);
	FVector Back = (Way * Along + Out * FMath::Sqrt(FMath::Max(0.0, Lower * Lower - Along * Along))).GetSafeNormal(); // from the wrist to the elbow

	// The hand is where it has to be: what the wrist does not give, the forearm does
	const double Bent = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(-FVector::DotProduct(Back, Fingers), -1.0, 1.0)));
	if (Bent > WristEasy)
	{
		FVector About = FVector::CrossProduct(Back, -Fingers);
		if (About.Normalize(1.e-4))
		{
			const double Stays = WristEasy + WristGives * (1.0 - FMath::Exp((WristEasy - Bent) / WristGives));
			Back = FQuat(About, FMath::DegreesToRadians(Bent - Stays)).RotateVector(Back);
		}
	}

	FArm Arm;
	Arm.Elbow = Wrist + Back * Lower;
	FVector Up = (Anchor - Arm.Elbow).GetSafeNormal(1.e-4, FVector::DownVector);
	if (CutEndSeen(Side, Arm.Elbow, Up) > 0.0)
	{
		// Down out of the view, as arms hang; aside, past the eye, only where that hides more of the longest arm's end
		const double Out1 = Side == Right ? 1.0 : -1.0;
		const FVector Below = FVector(-0.45, Out1 * 0.3, -0.84).GetSafeNormal(), Beside = FVector(-0.72, Out1 * 0.68, -0.12).GetSafeNormal();
		const double Better = CutEndSeen(Side, Arm.Elbow, Below, LongestUpper) - FMath::Max(0.0, CutEndSeen(Side, Arm.Elbow, Beside, LongestUpper));
		const FVector Away = FMath::Lerp(Below, Beside, FMath::SmoothStep(0.0, 4.0, Better)).GetSafeNormal();
		double Enough = 1.0, TooLittle = 0.0;
		for (int32 i = 0; i < 9; ++i)
		{
			const double Half = 0.5 * (Enough + TooLittle);
			(CutEndSeen(Side, Arm.Elbow, FMath::Lerp(Up, Away, Half).GetSafeNormal(1.e-4, Away)) > 0.0 ? TooLittle : Enough) = Half;
		}
		Up = FMath::Lerp(Up, Away, Enough).GetSafeNormal(1.e-4, Away);
		// The elbow itself is so far in the view that half an upper arm does not lead out of it: a longer one does
		if (CutEndSeen(Side, Arm.Elbow, Up) > 0.0)
		{
			double Short = 1.0;
			Arm.Longer = LongestUpper;
			for (int32 i = 0; i < 7; ++i)
			{
				const double Half = 0.5 * (Short + Arm.Longer);
				(CutEndSeen(Side, Arm.Elbow, Up, Half) > 0.0 ? Short : Arm.Longer) = Half;
			}
		}
	}
	Arm.Shoulder = Arm.Elbow + Up * (Upper * Arm.Longer);
	return Arm;
}

void FRYHandRig::PoseArm(int32 Side, const FArm& Arm, const FVector& Wrist, const FQuat& Turn, TArray<FTransform>& Bones) const
{
	const FSide& S = Sides[Side];
	const FVector RefUpper = (Ref[S.ForeArm].GetLocation() - Ref[S.Arm].GetLocation()).GetSafeNormal();
	const FVector RefLower = (Ref[S.Hand].GetLocation() - Ref[S.ForeArm].GetLocation()).GetSafeNormal();
	const FQuat LowerTurn = (FQuat::FindBetweenNormals(Turn.RotateVector(RefLower), (Wrist - Arm.Elbow).GetSafeNormal()) * Turn).GetNormalized();
	const FQuat UpperTurn = (FQuat::FindBetweenNormals(LowerTurn.RotateVector(RefUpper), (Arm.Elbow - Arm.Shoulder).GetSafeNormal()) * LowerTurn).GetNormalized();
	FVector UpperScale = Ref[S.Arm].GetScale3D();
	if (Arm.Longer > 1.0)
	{
		const FVector Along = Ref[S.Arm].GetRotation().UnrotateVector(RefUpper).GetAbs();
		UpperScale[Along.X > FMath::Max(Along.Y, Along.Z) ? 0 : Along.Y > Along.Z ? 1 : 2] *= Arm.Longer;
	}
	Bones[S.Arm] = FTransform((UpperTurn * Ref[S.Arm].GetRotation()).GetNormalized(), Arm.Shoulder, UpperScale);
	Bones[S.ForeArm] = FTransform((LowerTurn * Ref[S.ForeArm].GetRotation()).GetNormalized(), Arm.Elbow, Ref[S.ForeArm].GetScale3D());
	if (S.Shoulder != INDEX_NONE)
	{
		Bones[S.Shoulder] = FTransform((UpperTurn * Ref[S.Shoulder].GetRotation()).GetNormalized(),
			Arm.Shoulder + UpperTurn.RotateVector(Ref[S.Shoulder].GetLocation() - Ref[S.Arm].GetLocation()), Ref[S.Shoulder].GetScale3D());
	}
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
