// G-167: a prisoner's own view for pictures and measurements (Tools/UE5/view_hands_g167.py). Only in the editor, never in a game.
#include "Core/RYTestLibrary.h"

#if WITH_EDITOR
#include "AIController.h"
#include "Animation/MorphTarget.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/InteractableInterface.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "WorkStations/BaitGrinder.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/SeaCatch.h"
#include "Rendering/SkeletalMeshModel.h"
#include "MeshDescription.h"

namespace RYOwnViewTest
{
	ERYHandPose PoseOf(FName Name)
	{
		static const TCHAR* Names[] = { TEXT("Relaxed"), TEXT("Open"), TEXT("Fist"), TEXT("Grip"), TEXT("Point"), TEXT("Press"), TEXT("Flat"), TEXT("Hook"), TEXT("Cup"), TEXT("Claw"),
			TEXT("Pinch"), TEXT("Smoke"), TEXT("Lighter"), TEXT("PackHold") };
		for (int32 i = 0; i < static_cast<int32>(UE_ARRAY_COUNT(Names)); ++i)
		{
			if (Name == Names[i])
			{
				return static_cast<ERYHandPose>(i);
			}
		}
		return ERYHandPose::Relaxed;
	}

	/** What the hands close round: outside positive, inside negative (cm) */
	struct FSolid
	{
		FName Kind;
		FTransform At;
		FVector Half = FVector::ZeroVector;

		double Distance(const FVector& P) const
		{
			const FVector L = At.InverseTransformPositionNoScale(P);
			if (Kind == TEXT("Ball"))
			{
				return L.Size() - Half.X;
			}
			const FVector Q = Kind == TEXT("Rod") ? FVector(FMath::Sqrt(L.X * L.X + L.Y * L.Y) - Half.X, -1.e6, FMath::Abs(L.Z) - Half.Z) : L.GetAbs() - Half;
			return FVector(FMath::Max(Q.X, 0.0), FMath::Max(Q.Y, 0.0), FMath::Max(Q.Z, 0.0)).Size() + FMath::Min(Q.GetMax(), 0.0);
		}
	};

	/** The vertices of a poseable mesh as they are drawn now, relative to the eye, each with its place in the reference pose and the bone that leads it */
	struct FSkin
	{
		TArray<FVector> Now;
		TArray<FVector> Ref;
		TArray<FName> Bone;

		bool Read(const UPoseableMeshComponent* Of, const FTransform& Eye)
		{
			const USkeletalMesh* Mesh = Of ? Cast<USkeletalMesh>(Of->GetSkinnedAsset()) : nullptr;
			const FSkeletalMeshModel* Model = Mesh ? Mesh->GetImportedModel() : nullptr;
			if (!Model || Model->LODModels.Num() == 0)
			{
				return false;
			}
			TArray<FMatrix44f> Pose;
			Of->CacheRefToLocalMatrices(Pose);
			const FReferenceSkeleton& Skeleton = Mesh->GetRefSkeleton();
			TArray<FVector3f> Shift;
			for (const TPair<const UMorphTarget*, int32>& Active : Of->ActiveMorphTargets)
			{
				const float Weight = Of->MorphTargetWeights.IsValidIndex(Active.Value) ? Of->MorphTargetWeights[Active.Value] : 0.f;
				if (!Active.Key || Weight == 0.f)
				{
					continue;
				}
				for (const FMorphTargetDelta& D : Active.Key->GetMorphTargetDeltas(0))
				{
					if (Shift.Num() <= static_cast<int32>(D.SourceIdx))
					{
						Shift.SetNumZeroed(D.SourceIdx + 1);
					}
					Shift[D.SourceIdx] += D.PositionDelta * Weight;
				}
			}
			const FTransform ToEye = Of->GetComponentTransform().GetRelativeTransform(Eye);
			int32 Index = 0;
			for (const FSkelMeshSection& Section : Model->LODModels[0].Sections)
			{
				for (const FSoftSkinVertex& V : Section.SoftVertices)
				{
					const FVector3f P = V.Position + (Shift.IsValidIndex(Index) ? Shift[Index] : FVector3f::ZeroVector);
					FVector3f Sum = FVector3f::ZeroVector;
					float All = 0.f, Most = 0.f;
					int32 Leads = 0;
					for (int32 i = 0; i < MAX_TOTAL_INFLUENCES; ++i)
					{
						if (V.InfluenceWeights[i] == 0 || !Section.BoneMap.IsValidIndex(V.InfluenceBones[i]))
						{
							continue;
						}
						const int32 B = Section.BoneMap[V.InfluenceBones[i]];
						const float W = V.InfluenceWeights[i] / 65535.f;
						Sum += FVector3f(Pose[B].TransformPosition(P)) * W;
						All += W;
						if (W > Most)
						{
							Most = W;
							Leads = B;
						}
					}
					Now.Add(ToEye.TransformPosition(FVector(Sum / FMath::Max(All, 1.e-4f))));
					Ref.Add(FVector(V.Position));
					Bone.Add(Skeleton.GetBoneName(Leads));
					++Index;
				}
			}
			return Now.Num() > 0;
		}

		/** How far the cut end of this side (0 left, 1 right) is inside the picture: 0 = on its edge, 1 = in its middle, below 0 = outside */
		double CutSeen(int32 Side, double HalfWidth, double HalfHeight) const
		{
			double Nearest = 1.e6, Seen = -9.0;
			for (const FVector& R : Ref)
			{
				if ((R.X < 0.0) == (Side == 1))
				{
					Nearest = FMath::Min(Nearest, FMath::Abs(R.X));
				}
			}
			for (int32 i = 0; i < Ref.Num(); ++i)
			{
				if ((Ref[i].X < 0.0) == (Side == 1) && FMath::Abs(Ref[i].X) < Nearest + 1.5 && Now[i].X > 0.5)
				{
					Seen = FMath::Max(Seen, 1.0 - FMath::Max(FMath::Abs(Now[i].Y) / (Now[i].X * HalfWidth), FMath::Abs(Now[i].Z) / (Now[i].X * HalfHeight)));
				}
			}
			return Seen;
		}
	};

	FString Say(const FVector& V)
	{
		return FString::Printf(TEXT("[%.2f,%.2f,%.2f]"), V.X, V.Y, V.Z);
	}

	/** Degrees Turn goes round Axis */
	double TwistOf(const FQuat& Turn, const FVector& Axis)
	{
		FQuat Swing, Twist;
		Turn.ToSwingTwist(Axis, Swing, Twist);
		return FMath::RadiansToDegrees(FMath::UnwindRadians(Twist.GetTwistAngle(Axis)));
	}

	/** The handle of the tool in the hand near the fist, relative to the eye: its middle line and how thick it is */
	bool ShaftOf(const ACH_Prisoner* Prisoner, const FTransform& Eye, FSolid& Out, FString& Say2)
	{
		TInlineComponentArray<UStaticMeshComponent*> All(Prisoner);
		for (const UStaticMeshComponent* C : All)
		{
			const FMeshDescription* D = C->GetFName() == TEXT("EquippedToolMesh") && C->IsVisible() && C->GetStaticMesh() ? C->GetStaticMesh()->GetMeshDescription(0) : nullptr;
			if (!D)
			{
				continue;
			}
			const bool bOwnHandle = Prisoner->GetToolsComponent()->GetEquippedToolSlot() > 3; // these lie in the fist with their origin
			const FVector At(0.0, 0.0, bOwnHandle ? 0.0 : 20.0);
			TVertexAttributesConstRef<FVector3f> Places = D->GetVertexPositions();
			FBox2D Box(ForceInit);
			TArray<FVector2D> Ring;
			for (const FVertexID V : D->Vertices().GetElementIDs())
			{
				const FVector P(Places[V]);
				if (FMath::Abs(P.Z - At.Z) < 4.0 && P.X * P.X + P.Y * P.Y < 36.0)
				{
					Box += FVector2D(P.X, P.Y);
					Ring.Add(FVector2D(P.X, P.Y));
				}
			}
			if (Ring.Num() < 3)
			{
				return false;
			}
			const FVector2D Middle = Box.GetCenter();
			double Least = 1.e6, Most = 0.0;
			for (const FVector2D& P : Ring)
			{
				Least = FMath::Min(Least, FVector2D::Distance(P, Middle));
				Most = FMath::Max(Most, FVector2D::Distance(P, Middle));
			}
			const FTransform Tool = C->GetComponentTransform().GetRelativeTransform(Eye);
			const double Scale = Tool.GetScale3D().X;
			Out.Kind = TEXT("Rod");
			Out.At = FTransform(Tool.GetRotation(), Tool.TransformPosition(FVector(Middle.X, Middle.Y, At.Z)));
			Out.Half = FVector(0.25 * (Box.GetSize().X + Box.GetSize().Y) * Scale, 0.0, 9.0 * Scale);
			Say2 = FString::Printf(TEXT("{\"middle\":[%.2f,%.2f],\"size\":[%.2f,%.2f],\"radius\":[%.2f,%.2f],\"scale\":%.3f}"), Middle.X, Middle.Y, Box.GetSize().X, Box.GetSize().Y, Least, Most, Scale);
			return true;
		}
		return false;
	}

	bool Ready(ACH_Prisoner* Prisoner, UCameraComponent*& OutCamera)
	{
		OutCamera = Prisoner ? Prisoner->FindComponentByClass<UCameraComponent>() : nullptr;
		return OutCamera && Prisoner->GetWorld() && !Prisoner->GetWorld()->IsGameWorld() && Prisoner->GetFirstPersonHands() && Prisoner->GetFirstPersonHands()->IsUsable();
	}
}
#endif

FString URYTestLibrary::OwnViewForTest(ACH_Prisoner* Prisoner, const FRYOwnViewCase& Case, float Seconds)
{
#if WITH_EDITOR
	using namespace RYOwnViewTest;
	UCameraComponent* Camera = nullptr;
	if (!Ready(Prisoner, Camera))
	{
		return FString();
	}
	if (!Prisoner->Controller)
	{
		Prisoner->Controller = Prisoner->GetWorld()->SpawnActor<AAIController>(); // not possessed: only the view is needed
		Prisoner->Controller->SetFlags(RF_Transient);
	}
	GFrameCounter = FMath::Max<uint64>(GFrameCounter, 1); // a commandlet stands at 0, which the hands read as "never held"
	Prisoner->GetMesh()->SetVisibility(false, true);
	URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands();
	UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent();
	Hands->SetOnlyOwnerSee(false);
	Tools->Debug_Equip(Case.ToolSlot);
	UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement();
	Move->SetMovementMode(Case.bSwims ? MOVE_Swimming : Case.Falling != 0.f ? MOVE_Falling : MOVE_Walking);
	const float Ahead = static_cast<float>(Prisoner->GetActorRotation().Yaw);
	Move->Velocity = FRotator(0.f, Ahead, 0.f).RotateVector(FVector(Case.Speed, 0.0, 0.0)) + FVector(0.0, 0.0, Case.Falling);
	FRotator Eyes = Case.Look + FRotator(0.f, Ahead, 0.f);
	constexpr float Step = 1.f / 60.f;
	const int32 Steps = FMath::Max(1, FMath::RoundToInt(Seconds / Step));
	for (int32 i = 0; i < Steps; ++i)
	{
		Prisoner->Controller->SetControlRotation(Eyes);
		Camera->SetWorldRotation(Eyes);
		if (Case.Holds == TEXT("Between"))
		{
			Hands->HoldBetweenHands(Case.Held, Case.HalfSize, Case.Size, Case.Solid == TEXT("Ball"));
		}
		else if (Case.Holds == TEXT("Fist"))
		{
			Hands->HoldInFist(Case.Held, Case.Size, false, static_cast<float>(Case.HalfSize.X)); // as thick as the thing itself
		}
		else if (Case.Holds == TEXT("Small"))
		{
			if (!Case.PoseLeft.IsNone()) { Hands->HoldSmall(FRYHandRig::Left, PoseOf(Case.PoseLeft), Case.HeldLeft); }
			if (!Case.Pose.IsNone()) { Hands->HoldSmall(FRYHandRig::Right, PoseOf(Case.Pose), Case.Held); }
		}
		else if (Case.Holds == TEXT("Cards"))
		{
			Hands->HoldCards(Case.Held, Case.CardsUp, Case.Shoulder);
		}
		if (i == 0)
		{
			if (Case.bSwing)
			{
				Tools->PlayTactileSwing();
			}
			if (Case.bCharge)
			{
				Tools->HandlePrimaryUse();
			}
			const int64 Gesture = Case.Gesture.IsNone() ? INDEX_NONE : StaticEnum<ERYHandGesture>()->GetValueByNameString(Case.Gesture.ToString());
			if (Gesture != INDEX_NONE)
			{
				Hands->PlayGesture(static_cast<ERYHandGesture>(Gesture), FTransform(Eyes, Camera->GetComponentLocation()).TransformPosition(Case.At), Case.Side);
			}
		}
		Tools->TickComponent(Step, LEVELTICK_All, nullptr);
		if (i + 1 < Steps)
		{
			Eyes += Case.Turning * Step;
		}
	}
	return OwnHandsReport(Prisoner, Case);
#else
	return FString();
#endif
}

FTransform URYTestLibrary::SlapViewForTest(ACH_Prisoner* Prisoner, ESeaCatchType Kind, int32 Index, float Seconds, bool bOwnView)
{
#if WITH_EDITOR
	using namespace RYOwnViewTest;
	UCameraComponent* Camera = nullptr;
	if (!Ready(Prisoner, Camera))
	{
		return FTransform::Identity;
	}
	UWorld* World = Prisoner->GetWorld();
	if (bOwnView && !Prisoner->Controller)
	{
		Prisoner->Controller = World->SpawnActor<AAIController>(); // not possessed: only the view is needed
		Prisoner->Controller->SetFlags(RF_Transient);
	}
	GFrameCounter = FMath::Max<uint64>(GFrameCounter, 1);
	const FRotator Eyes(-8.f, Prisoner->GetActorRotation().Yaw, 0.f);
	USkeletalMeshComponent* Body = Prisoner->GetMesh();
	if (bOwnView)
	{
		Body->SetVisibility(false, true);
		Prisoner->Controller->SetControlRotation(Eyes);
		Camera->SetWorldRotation(Eyes);
		Prisoner->GetFirstPersonHands()->SetOnlyOwnerSee(false);
	}
	Prisoner->GetToolsComponent()->Debug_Equip(0);
	ACaughtSeaActor* Fish = Prisoner->GetHeldFloppingFish();
	if (!Fish)
	{
		Fish = World->SpawnActor<ACaughtSeaActor>(Prisoner->GetActorLocation(), FRotator::ZeroRotator);
		Fish->CatchType = Kind;
		Fish->CatchState = ECaughtSeaState::HeldInHand;
		Fish->HoldingPrisoner = Prisoner;
		Prisoner->PickupFloppingFish(Fish);
		Fish->DispatchBeginPlay();
	}
	constexpr float Step = 1.f / 60.f;
	const int32 Before = bOwnView ? 120 : 20, // without a controller the fish falls after a second
		 After = FMath::Max(0, FMath::RoundToInt(Seconds / Step));
	for (int32 i = 0; i < Before + After; ++i)
	{
		if (i == Before)
		{
			Fish->Multicast_PlayCatchSFX_Implementation(static_cast<uint8>(2 + Index), FVector::ZeroVector);
		}
		Fish->Tick(Step);
		if (bOwnView)
		{
			Prisoner->GetToolsComponent()->TickComponent(Step, LEVELTICK_All, nullptr);
		}
		else
		{
			Body->TickAnimation(Step, false);
			Body->RefreshBoneTransforms();
		}
	}
	return FTransform(Eyes, Camera->GetComponentLocation());
#else
	return FTransform::Identity;
#endif
}

bool URYTestLibrary::HangFishForTest(ACH_Prisoner* Prisoner, ESeaCatchType Kind)
{
#if WITH_EDITOR
	if (!Prisoner)
	{
		return false;
	}
	GFrameCounter = FMath::Max<uint64>(GFrameCounter, 1);
	ACaveOddity* Fish = ACaveOddity::OnBackOf(Prisoner);
	if (!Fish)
	{
		Fish = ACaveOddity::PopGoods(Prisoner->GetWorld(), FRYSeaCatch::FishItem(Kind), Prisoner->GetActorLocation(), FVector::ZeroVector);
		if (!Fish)
		{
			return false;
		}
		Fish->DispatchBeginPlay();
		if (!Fish->HangOnBack(Prisoner))
		{
			Fish->Destroy();
			return false;
		}
	}
	Prisoner->GetMesh()->TickAnimation(1.f / 60.f, false);
	Prisoner->GetMesh()->RefreshBoneTransforms();
	Fish->Tick(1.f / 60.f);
	return ACaveOddity::OnBackOf(Prisoner) == Fish;
#else
	return false;
#endif
}

void URYTestLibrary::GrindForTest(ABaitGrinder* Grinder, ESeaCatchType Kind, FVector From, float Seconds)
{
#if WITH_EDITOR
	if (Grinder)
	{
		Grinder->ShowGrind(FRYSeaCatch::RowName(Kind), 0.f, From);
		for (float At = 0.f; At < Seconds; At += 1.f / 60.f)
		{
			Grinder->Tick(1.f / 60.f);
		}
	}
#endif
}

FString URYTestLibrary::OwnHandsReport(ACH_Prisoner* Prisoner, const FRYOwnViewCase& Case)
{
#if WITH_EDITOR
	using namespace RYOwnViewTest;
	UCameraComponent* Camera = nullptr;
	if (!Ready(Prisoner, Camera))
	{
		return FString();
	}
	URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands();
	const FTransform Eye(Camera->GetComponentQuat(), Camera->GetComponentLocation());
	const USkeletalMesh* Mesh = Cast<USkeletalMesh>(Hands->GetSkinnedAsset());
	FRYHandRig Rig;
	if (!Mesh || !Rig.Init(Mesh->GetRefSkeleton()))
	{
		return FString();
	}
	const FTransform ToEye = Hands->GetComponentTransform().GetRelativeTransform(Eye);
	const double Scale = ToEye.GetScale3D().X;
	FSkin Arms, Sleeve;
	Arms.Read(Hands, Eye);
	const bool bSleeve = Sleeve.Read(Hands->GetSleeve(), Eye);

	FSolid Solid[2]; // what each hand holds, in the view
	bool bSolid[2] = { false, false };
	FString Shaft = TEXT("null");

	auto Placed = [&](const FTransform& InView) { return FTransform(InView.GetRotation(), InView.GetLocation() * Case.Size); };
	if (Case.ToolSlot > 0)
	{
		bSolid[1] = ShaftOf(Prisoner, Eye, Solid[1], Shaft);
		Solid[0] = Solid[1];
		bSolid[0] = bSolid[1] && Case.ToolSlot < 3; // both fists on the one handle
	}
	else if (!Case.Holds.IsNone() && Case.Holds != TEXT("Cards"))
	{
		Solid[1] = Solid[0] = { Case.Solid, Placed(Case.Held), Case.HalfSize * Case.Size };
		bSolid[1] = Case.Holds != TEXT("Small") || !Case.Pose.IsNone();
		bSolid[0] = Case.Holds == TEXT("Between");
		if (Case.Holds == TEXT("Small") && !Case.PoseLeft.IsNone())
		{
			Solid[0].At = Placed(Case.HeldLeft);
			bSolid[0] = true;
		}
	}

	auto Turn = [&](int32 Bone)
	{
		return (Hands->GetBoneTransformByName(Mesh->GetRefSkeleton().GetBoneName(Bone), EBoneSpaces::ComponentSpace).GetRotation() * Rig.Ref[Bone].GetRotation().Inverse()).GetNormalized();
	};
	auto At = [&](int32 Bone) { return ToEye.TransformPosition(Hands->GetBoneTransformByName(Mesh->GetRefSkeleton().GetBoneName(Bone), EBoneSpaces::ComponentSpace).GetLocation()); };
	FString Out = FString::Printf(TEXT("{\"shown\":%d,\"scale\":%.3f,\"shaft\":%s"), Hands->IsVisible(), Scale, *Shaft);
	static const TCHAR* Fingers[FRYHandRig::NumFingers] = { TEXT("Thumb"), TEXT("Index"), TEXT("Middle"), TEXT("Ring"), TEXT("Pinky") };
	for (int32 s = 0; s < 2; ++s)
	{
		const FRYHandRig::FSide& S = Rig.Sides[s];
		const FVector Shoulder = At(S.Arm), Elbow = At(S.ForeArm), Wrist = At(S.Hand), Knuckle = At(S.Finger[2][0]), Tip = At(S.Finger[2][2]);
		const FVector RefUpper = (Rig.Ref[S.ForeArm].GetLocation() - Rig.Ref[S.Arm].GetLocation()).GetSafeNormal();
		const FVector RefLower = (Rig.Ref[S.Hand].GetLocation() - Rig.Ref[S.ForeArm].GetLocation()).GetSafeNormal();
		const FQuat Upper = Turn(S.Arm), Lower = Turn(S.ForeArm), Hand = Turn(S.Hand);
		const FVector Along = Hand.RotateVector(S.Fingers), Forearm = Lower.RotateVector(RefLower);
		Out += FString::Printf(TEXT(",\"%s\":{\"shoulder\":%s,\"elbow\":%s,\"wrist\":%s,\"knuckle\":%s,\"tip\":%s,\"stretch\":%.3f,\"elbow_bend\":%.0f,\"elbow_twist\":%.0f,\"wrist_bend\":%.0f,\"wrist_twist\":%.0f"),
			s ? TEXT("R") : TEXT("L"), *Say(Shoulder), *Say(Elbow), *Say(Wrist), *Say(Knuckle), *Say(Tip),
			FVector::Dist(Shoulder, Elbow) / FMath::Max(0.01, S.UpperLength * Scale),
			FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Upper.RotateVector(RefUpper), Forearm), -1.0, 1.0))),
			TwistOf(Upper.Inverse() * Lower, RefLower),
			FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Along, Forearm), -1.0, 1.0))),
			TwistOf(Lower.Inverse() * Hand, RefLower));
		const FSkin& Ends = bSleeve ? Sleeve : Arms;
		const double Wide = FMath::Tan(FMath::DegreesToRadians(55.0));
		Out += FString::Printf(TEXT(",\"cut90\":%.2f,\"cut110\":%.2f,\"cut43\":%.2f"),
			FMath::Max(Arms.CutSeen(s, 1.0, 0.5625), Ends.CutSeen(s, 1.0, 0.5625)), FMath::Max(Arms.CutSeen(s, Wide, Wide * 0.5625), Ends.CutSeen(s, Wide, Wide * 0.5625)),
			FMath::Max(Arms.CutSeen(s, 1.0, 0.75), Ends.CutSeen(s, 1.0, 0.75)));
		// Nearer than 10 cm the engine draws nothing: a hole in what is seen of the arm
		int32 Clipped = 0;
		for (int32 i = 0; i < Arms.Now.Num(); ++i)
		{
			const FVector& V = Arms.Now[i];
			Clipped += (Arms.Ref[i].X < 0.0) == (s == 1) && V.X > 0.0 && V.X < 10.0 && FMath::Abs(V.Y) < V.X && FMath::Abs(V.Z) < V.X * 0.5625;
		}
		Out += FString::Printf(TEXT(",\"clipped\":%d"), Clipped);
		if (bSolid[s])
		{
			double Near[FRYHandRig::NumFingers + 1];
			for (double& N : Near) { N = 1.e6; }
			for (int32 i = 0; i < Arms.Now.Num(); ++i)
			{
				if ((Arms.Ref[i].X < 0.0) != (s == 1))
				{
					continue;
				}
				const FString Bone = Arms.Bone[i].ToString();
				if (!Bone.Contains(TEXT("Hand")))
				{
					continue;
				}
				int32 Part = FRYHandRig::NumFingers;
				for (int32 f = 0; f < FRYHandRig::NumFingers; ++f)
				{
					if (Bone.Contains(Fingers[f])) { Part = f; }
				}
				Near[Part] = FMath::Min(Near[Part], Solid[s].Distance(Arms.Now[i]) / Scale); // in the hand's own cm
			}
			Out += FString::Printf(TEXT(",\"gap\":[%.2f,%.2f,%.2f,%.2f,%.2f,%.2f],\"thick\":%.2f"), Near[0], Near[1], Near[2], Near[3], Near[4], Near[5], Solid[s].Half.X / Scale);
		}
		Out += TEXT("}");
	}
	return Out + TEXT("}");
#else
	return FString();
#endif
}
