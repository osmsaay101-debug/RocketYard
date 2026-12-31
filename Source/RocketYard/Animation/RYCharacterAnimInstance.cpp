#include "Animation/RYCharacterAnimInstance.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "AnimNodes/AnimNode_Slot.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Character.h"
#include "Player/COMP_Avatar.h"
#include "Player/RYHandRig.h"
#include "TwoBoneIK.h"

const FName URYCharacterAnimInstance::UpperBodySlotName(TEXT("UpperBody"));

// ---------------------------------------------------------------------------------------------------------------------
// FRYClip

float FRYClip::GetStart() const
{
	return Anim ? FMath::Clamp(StartTime, 0.f, Anim->GetPlayLength()) : 0.f;
}

float FRYClip::GetEnd() const
{
	if (!Anim)
	{
		return 0.f;
	}
	const float Length = Anim->GetPlayLength();
	return EndTime < 0.f ? Length : FMath::Clamp(EndTime, GetStart(), Length);
}

float FRYClip::GetDuration() const
{
	return (GetEnd() - GetStart()) / FMath::Max(0.01f, FMath::Abs(PlayRate));
}

float FRYClip::TimeAt(float StateTime) const
{
	const float Start = GetStart();
	const float Range = GetEnd() - Start;
	if (Range <= KINDA_SMALL_NUMBER)
	{
		return Start;
	}
	const float T = StateTime * FMath::Max(0.01f, PlayRate);
	if (bPingPong)
	{
		const float P = FMath::Fmod(T, 2.f * Range);
		return Start + (P <= Range ? P : 2.f * Range - P);
	}
	if (bLoop)
	{
		return Start + FMath::Fmod(T, Range);
	}
	return FMath::Min(Start + T, Start + Range);
}

// ---------------------------------------------------------------------------------------------------------------------
// Stride measurement

FRYClipStride URYLocomotionBlendSet::MeasureStride(UAnimSequence* Anim, FName LeftFoot, FName RightFoot)
{
	FRYClipStride Out;
	if (!Anim || !Anim->GetSkeleton() || Anim->GetPlayLength() <= KINDA_SMALL_NUMBER)
	{
		return Out;
	}

	// Game thread only (called from NativeInitializeAnimation and editor tools)
	static TMap<FString, FRYClipStride> Cache;
	const FString Key = Anim->GetPathName() + TEXT("|") + LeftFoot.ToString() + TEXT("|") + RightFoot.ToString();
	if (const FRYClipStride* Found = Cache.Find(Key))
	{
		return *Found;
	}

	const FReferenceSkeleton& Ref = Anim->GetSkeleton()->GetReferenceSkeleton();
	const int32 Feet[2] = { Ref.FindBoneIndex(LeftFoot), Ref.FindBoneIndex(RightFoot) };
	if (Feet[0] == INDEX_NONE || Feet[1] == INDEX_NONE)
	{
		return Out;
	}

	constexpr int32 NumSamples = 90;
	const float Length = Anim->GetPlayLength();
	const float Dt = Length / NumSamples;
	float Speeds[2] = { 0.f, 0.f };
	float Phases[2] = { 0.f, 0.5f };

	for (int32 F = 0; F < 2; ++F)
	{
		TArray<FVector> Pos;
		Pos.SetNum(NumSamples);
		for (int32 K = 0; K < NumSamples; ++K)
		{
			const double Time = Length * K / NumSamples;
			FTransform Acc = FTransform::Identity;
			for (int32 Bone = Feet[F]; Bone != INDEX_NONE; Bone = Ref.GetParentIndex(Bone))
			{
				FTransform Local;
				Anim->GetBoneTransform(Local, FSkeletonPoseBoneIndex(Bone), FAnimExtractContext(Time), false);
				Acc = Acc * Local;
			}
			Pos[K] = Acc.GetLocation();
		}

		float ZMin = TNumericLimits<float>::Max();
		float ZMax = TNumericLimits<float>::Lowest();
		for (const FVector& P : Pos)
		{
			ZMin = FMath::Min(ZMin, static_cast<float>(P.Z));
			ZMax = FMath::Max(ZMax, static_cast<float>(P.Z));
		}
		if (ZMax - ZMin < 1.f)
		{
			Cache.Add(Key, Out);
			return Out; // the foot never lifts: not a stepping clip
		}

		const float Band = ZMin + 0.08f * (ZMax - ZMin);
		TArray<float> Velocities;
		int32 TouchDown = INDEX_NONE;
		for (int32 K = 0; K < NumSamples; ++K)
		{
			const int32 Prev = (K + NumSamples - 1) % NumSamples;
			const int32 Next = (K + 1) % NumSamples;
			const bool bPlanted = Pos[K].Z <= Band;
			if (bPlanted && Pos[Next].Z <= Band)
			{
				Velocities.Add(static_cast<float>(FVector::Dist2D(Pos[K], Pos[Next])) / Dt);
			}
			if (bPlanted && Pos[Prev].Z > Band && TouchDown == INDEX_NONE)
			{
				TouchDown = K;
			}
		}
		if (Velocities.Num() == 0 || TouchDown == INDEX_NONE)
		{
			Cache.Add(Key, Out);
			return Out;
		}
		Velocities.Sort();
		Speeds[F] = Velocities[Velocities.Num() / 2];
		Phases[F] = static_cast<float>(TouchDown) / NumSamples;
	}

	Out.Speed = 0.5f * (Speeds[0] + Speeds[1]);
	Out.LeftPlantPhase = Phases[0];
	Out.RightPlantPhase = Phases[1];
	Out.bValid = Out.Speed > 1.f;
	Cache.Add(Key, Out);
	return Out;
}

// ---------------------------------------------------------------------------------------------------------------------
// Graph data

namespace RYAnim
{
	constexpr int32 NumStates = static_cast<int32>(ERYAnimState::Count);
	constexpr int32 NumOverlays = static_cast<int32>(ERYAnimOverlay::Count);

	struct FMoveSample
	{
		const UAnimSequence* Anim = nullptr;
		float Speed = 0.f;
		/** Seconds per cycle at this sample's play rate (the solver's length). */
		float Length = 1.f;
		/** Seconds of the clip itself. */
		float AnimLength = 1.f;
		/** Normalized time of this clip's left touch-down, so all samples step together. */
		float LeftPlant = 0.f;
	};

	/** Copied from the instance on the game thread, read by the worker thread. */
	struct FConfig
	{
		const UAnimSequence* Idle = nullptr;
		TArray<FMoveSample> Moving;
		float RightPlantRel = 0.5f;
		FRYClip States[NumStates];
		TArray<FRYClip> Acts;
		const UAnimSequence* Overlays[NumOverlays] = {};
		TArray<FString> OverlayRoots;
		TArray<FName> UpperRoots;
		FName Pelvis;
		TArray<FName> Spine;
		float StateBlend = 0.2f;
		float MaxHipYaw = 65.f;
		float FallDelay = 0.22f;
		float LandAfter = 0.3f;
		bool bFootIK = true;
		FName Feet[2];
		float FootMaxOffset = 45.f;
		float FootMaxTilt = 30.f;
		FName Hands[2];
		FName PushHands[2];
		TArray<FName> AimBones;
		float MaxAimPitch = 55.f;
		const UAnimSequence* CrouchIdle = nullptr;
		FMoveSample CrouchMove;
		bool bCrouchMove = false;
		float CrouchRightPlantRel = 0.5f;
		// G-73
		FMoveSample PushMove;
		bool bPushMove = false;
		float PushRightPlantRel = 0.5f;
		FVector PushReference = FVector::ZeroVector;
		// G-102: the fist's own frame in the bone of the hand (+Z towards the thumb, +X along the fingers)
		FTransform Fist[2];
		bool bFist = false;
		FRYHandRig HandRig; // G-353; not valid: a body with the old hands
		float KneeDrop = 0.f;
	};

	FTransform ComponentSpace(const FCompactPose& Pose, FCompactPoseBoneIndex Bone)
	{
		FTransform Acc = FTransform::Identity;
		while (Bone.IsValid())
		{
			Acc = Acc * Pose[Bone];
			Bone = Pose.GetParentBoneIndex(Bone);
		}
		return Acc;
	}

	/** Rotates a bone about the component's vertical axis by Degrees, given its parent's component transform. */
	void YawBone(FCompactPose& Pose, FCompactPoseBoneIndex Bone, const FTransform& ParentCS, float Degrees)
	{
		const FTransform Turn(FQuat(FVector::UpVector, FMath::DegreesToRadians(Degrees)));
		Pose[Bone] = Pose[Bone] * ParentCS * Turn * ParentCS.Inverse();
		Pose[Bone].NormalizeRotation();
	}

	void SampleClip(const UAnimSequence* Anim, float Time, bool bLoop, FPoseContext& Out)
	{
		if (!Anim)
		{
			Out.ResetToRefPose();
			return;
		}
		FAnimationPoseData Data(Out);
		Anim->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(Time), false, FDeltaTimeRecord(), bLoop));
	}

	/** Accumulating blend: Into ends up as the weighted mix of everything added so far. */
	void AddWeighted(FPoseContext& Into, float& IntoWeight, const FPoseContext& Pose, float Weight)
	{
		const float Alpha = Weight / FMath::Max(KINDA_SMALL_NUMBER, IntoWeight + Weight);
		for (FCompactPoseBoneIndex Bone : Into.Pose.ForEachBoneIndex())
		{
			Into.Pose[Bone].BlendWith(Pose.Pose[Bone], Alpha);
		}
		IntoWeight += Weight;
	}

	const TCHAR* StateName(ERYAnimState State)
	{
		switch (State)
		{
		case ERYAnimState::Locomotion: return TEXT("Locomotion");
		case ERYAnimState::JumpStart:  return TEXT("JumpStart");
		case ERYAnimState::InAir:      return TEXT("InAir");
		case ERYAnimState::Land:       return TEXT("Land");
		case ERYAnimState::KnockFall:  return TEXT("KnockFall");
		case ERYAnimState::KnockLying: return TEXT("KnockLying");
		case ERYAnimState::KnockGetUp: return TEXT("KnockGetUp");
		case ERYAnimState::HandsUp:    return TEXT("HandsUp");
		case ERYAnimState::Act:        return TEXT("Act");
		case ERYAnimState::Trip:       return TEXT("Trip");
		case ERYAnimState::StandUp:    return TEXT("StandUp");
		case ERYAnimState::Swim:       return TEXT("Swim");
		case ERYAnimState::SitRocket:  return TEXT("SitRocket");
		case ERYAnimState::SitBoat:    return TEXT("SitBoat");
		case ERYAnimState::SitStool:   return TEXT("SitStool");
		case ERYAnimState::SitToilet:  return TEXT("SitToilet");
		case ERYAnimState::LieBed:     return TEXT("LieBed");
		case ERYAnimState::SitCards:   return TEXT("SitCards");
		case ERYAnimState::SitSofa:    return TEXT("SitSofa");
		case ERYAnimState::SitBar:     return TEXT("SitBar");
		case ERYAnimState::SitDrive:   return TEXT("SitDrive");
		case ERYAnimState::SitRideFront: return TEXT("SitRideFront");
		case ERYAnimState::SitRideBack: return TEXT("SitRideBack");
		case ERYAnimState::SitOkey:    return TEXT("SitOkey");
		case ERYAnimState::GymPullUp:  return TEXT("GymPullUp");
		case ERYAnimState::GymDips:    return TEXT("GymDips");
		case ERYAnimState::GymBench:   return TEXT("GymBench");
		case ERYAnimState::Push:       return TEXT("Push");
		default:                       return TEXT("?");
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The character node

struct FAnimNode_RYCharacter : public FAnimNode_Base
{
	FRYCharacterAnimProxy* Proxy = nullptr;

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override;
	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override;
	virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override;
	virtual void Evaluate_AnyThread(FPoseContext& Output) override;

private:
	struct FLayer
	{
		ERYAnimState State = ERYAnimState::Locomotion;
		int32 Act = INDEX_NONE;
		float Time = 0.f;
		float Weight = 0.f;
	};

	TArray<FLayer, TInlineAllocator<4>> Layers;
	ERYAnimState Current = ERYAnimState::Locomotion;
	int32 CurrentAct = INDEX_NONE;
	float StateTime = 0.f;
	float BlendTime = 0.2f;
	float AirTime = 0.f;
	float LastAirTime = 0.f;

	float Speed = 0.f;
	float IdleTime = 0.f;
	float Phase = 0.f;
	float IdleWeight = 1.f;
	TArray<float> MoveWeights;
	float HipYaw = 0.f;
	bool bBackward = false;

	// G-280: the feet stay where they are while a standing body turns, and step after it; the body leans with its weight; knees give on landing
	float LastBodyYaw = 0.f;
	bool bBodyYawKnown = false;
	float StandYaw = 0.f;
	float TurnRate = 0.f;
	float StillTime = 0.f;
	bool bSteppingRound = false;
	float TurnStep = 0.f;
	FVector2D LastVelocity = FVector2D::ZeroVector;
	float LeanForward = 0.f;
	float LeanSide = 0.f;
	float FallSpeed = 0.f;
	bool bWasInAir = false;
	float LandDip = 0.f;
	float LandDipSpeed = 0.f;
	void UpdateWeight(float DeltaTime);
	void ApplyLean(FPoseContext& Out) const;

	float OverlayWeights[RYAnim::NumOverlays] = {};
	float OverlayTime = 0.f;

	float UpperSlotWeight = 0.f;
	float UpperSourceWeight = 1.f;
	float UpperTotalWeight = 0.f;

	TArray<float> OverlayMasks[RYAnim::NumOverlays];
	TArray<uint8> UpperMask;
	FCompactPoseBoneIndex PelvisIndex = FCompactPoseBoneIndex(INDEX_NONE);
	TArray<FCompactPoseBoneIndex> SpineIndices;

	// Foot IK: [foot] = ankle, knee, thigh
	FCompactPoseBoneIndex FootIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	FCompactPoseBoneIndex KneeIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	FCompactPoseBoneIndex ThighIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	float FootOffset[2] = { 0.f, 0.f };
	FQuat FootTilt[2] = { FQuat::Identity, FQuat::Identity };
	float PelvisOffset = 0.f;
	float FootIKWeight = 0.f;

	// G-58, hands above the ground: [hand] = wrist, elbow, shoulder, finger tips
	FCompactPoseBoneIndex HandIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	FCompactPoseBoneIndex ElbowIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	FCompactPoseBoneIndex ArmIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };
	TArray<FCompactPoseBoneIndex, TInlineAllocator<3>> TipIndices[2];
	// G-61: [hand] = roots of the index, middle and little finger; they span the palm
	FCompactPoseBoneIndex PalmIndex[2][3] = { { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) },
		{ FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) } };
	float HoldWeight = 0.f;
	float PlaceWeight = 0.f;
	FTransform ToolPlace = FTransform::Identity;
	FTransform ToolInHand = FTransform::Identity;
	bool bToolOneHand = false;

	// Aim offset: the look pitch spread over the spine, neck and head
	TArray<FCompactPoseBoneIndex> AimIndices;
	float AimPitch = 0.f;
	float HeadYaw = 0.f;
	float AimWeight = 0.f;

	// Crouch (F3-09): crossfade weight, idle-to-walk blend and the walk cycle's own phase
	float CrouchWeight = 0.f;
	float CrouchMoveAlpha = 0.f;
	float CrouchPhase = 0.f;
	float CrouchIdleTime = 0.f;

	// G-73, pushing. The edge is kept while the pose fades out
	struct FPush
	{
		FVector Rim[2] = { FVector::ZeroVector, FVector::ZeroVector };
		FVector Into = FVector::ForwardVector;
		float Effort = 0.f;
		float Phase = 0.f;
		float MoveAlpha = 0.f;
		float Yaw = 0.f;     // the body turns to the cart, the head keeps looking where he looks (degrees)
		FVector Shift = FVector::ZeroVector; // the body stands as far from the edge as in the clip
		float Lean = 0.f;    // more than in the clip (degrees)
		float Drop = 0.f;    // the hips go down for a low edge (cm)
		bool bFresh = true;
	} Push;
	/** What the clip itself does with the hands, before anything is bent: component space */
	struct FPushHands
	{
		FTransform Hand[2];
		FTransform Body; // the turn and shift the whole body got
		float Weight = 0.f;
	};
	FCompactPoseBoneIndex PushHandIndex[2] = { FCompactPoseBoneIndex(INDEX_NONE), FCompactPoseBoneIndex(INDEX_NONE) };

	// G-102: what the hands hold in his seat; kept while the pose fades out
	struct FSeatHold
	{
		bool bOn[2] = { false, false };
		FVector At[2] = { FVector::ZeroVector, FVector::ZeroVector };
		FVector Thumb[2] = { FVector::UpVector, FVector::UpVector };
		float Slide = 0.f;
		float Steer = 0.f;
		float Pulls = 0.f;
	} SeatHold;
	// G-353, the hands at an instrument; kept while they go back
	TArray<FCompactPoseBoneIndex, TInlineAllocator<FRYHandRig::NumTurns>> FingerIndex[2]; // five fingers, three each
	FRYHandAt PlayAt[2];
	FQuat PlayTurns[2][FRYHandRig::NumTurns];
	float PlayWeight = 0.f;
	/** G-124: kept while the pose fades out */
	float SeatScrub = 0.f;
	static bool IsGym(ERYAnimState State) { return State == ERYAnimState::GymPullUp || State == ERYAnimState::GymDips || State == ERYAnimState::GymBench; }

	void SetState(ERYAnimState State, int32 Act, float InBlendTime);
	void UpdateStateMachine(float DeltaTime);
	void UpdateLocomotion(float DeltaTime);
	float LayerWeight(ERYAnimState State) const;
	void EvaluateLayer(const FLayer& Layer, FPoseContext& Out) const;
	void EvaluateLocomotion(FPoseContext& Out) const;
	void UpdateCrouch(float DeltaTime);
	void EvaluateCrouch(FPoseContext& Out) const;
	void ApplyHipYaw(FPoseContext& Out) const;
	void ApplyOverlays(FPoseContext& Out) const;
	void ApplyUpperBodySlot(FPoseContext& Out) const;
	void UpdateFootIK(float DeltaTime);
	void ApplyFootIK(FPoseContext& Out) const;
	void KeepHandsAboveGround(FPoseContext& Out) const;
	/** G-61: the palms against what is carried */
	void ApplyHold(FPoseContext& Out) const;
	void ApplyToolPlace(FPoseContext& Out) const;
	/** Two-bone arm: the wrist goes to WristCS, the elbow stays on the side where the pose has it */
	void PutHand(FPoseContext& Out, int32 H, const FVector& WristCS, const FQuat& TurnCS, bool bElbowUp, const FVector* Pole = nullptr) const;
	void ApplyAim(FPoseContext& Out) const;
	void ApplyHeadYaw(FPoseContext& Out) const;
	void UpdatePush(float DeltaTime);
	void EvaluatePush(const FLayer& Layer, FPoseContext& Out) const;
	void ApplyPushBody(FPoseContext& Out, FPushHands& Hands) const;
	void ApplyPushHands(FPoseContext& Out, const FPushHands& Hands) const;
	/** G-102: turns a bone and all below it about its own joint (component space) */
	static void TurnBone(FCompactPose& Pose, FCompactPoseBoneIndex Bone, const FQuat& TurnCS);
	void UpdateSeatHold(float DeltaTime);
	void ApplySeatHold(FPoseContext& Out) const;
	/** G-361 */
	void ApplyArmsOut(FPoseContext& Out) const;
	float ArmsOut = 0.f;
	FVector ArmWay[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector ForearmWay[2] = { FVector::ZeroVector, FVector::ZeroVector };
	void UpdatePlay(float DeltaTime, bool bAllowed);
	/** G-353: both hands on what he plays, with the fingers the note wants */
	void ApplyPlay(FPoseContext& Out) const;
	/** G-126: the clip has the hand at the lips of a man who stands still: it goes along with the head */
	void ApplySmokeDraw(FPoseContext& Out) const;
	/** G-161: a big belly pushes the hanging arms aside */
	void ApplyArmSpread(FPoseContext& Out) const;
	/** G-167: the clips fit the plain body. A heavier one pushes the arms as far away as its skin has come out, and a lifted thigh pushes the hand off */
	void KeepArmsOffBody(FPoseContext& Out) const;
	/** The lowest bone of the spine in the rest pose (component space) */
	FTransform SpineRest = FTransform::Identity;
};

struct FRYCharacterAnimProxy : public FAnimInstanceProxy
{
	explicit FRYCharacterAnimProxy(UAnimInstance* InInstance)
		: FAnimInstanceProxy(InInstance)
	{
		FullBody.SlotName = FName(TEXT("DefaultSlot"));
		FullBody.bAlwaysUpdateSourcePose = true;
		FullBody.Source.SetLinkNode(&Character);
		Character.Proxy = this;
	}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &FullBody; }

	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& OutNodes) override
	{
		OutNodes.Add(&FullBody);
		OutNodes.Add(&Character);
	}

	FAnimNode_Slot FullBody;
	FAnimNode_RYCharacter Character;

	RYAnim::FConfig Config;
	FRYAnimInputs Inputs;

	// Written by the worker thread, drained on the game thread
	TArray<bool> PendingPlants;
	TArray<ERYAnimState> EnteredStates;
	ERYAnimState State = ERYAnimState::Locomotion;
	FString Debug;
	/** G-61: written by the evaluation, read on the game thread after it */
	FVector Palms = FVector::ZeroVector;
	bool bPalms = false;
};

void FAnimNode_RYCharacter::Initialize_AnyThread(const FAnimationInitializeContext& Context)
{
	FAnimNode_Base::Initialize_AnyThread(Context);
	Context.AnimInstanceProxy->RegisterSlotNodeWithAnimInstance(URYCharacterAnimInstance::UpperBodySlotName);

	Layers.Reset();
	Layers.Add(FLayer{ ERYAnimState::Locomotion, INDEX_NONE, 0.f, 1.f });
	Current = ERYAnimState::Locomotion;
	CurrentAct = INDEX_NONE;
	StateTime = 0.f;
	if (Proxy)
	{
		Proxy->EnteredStates.Add(Current);
	}
}

void FAnimNode_RYCharacter::CacheBones_AnyThread(const FAnimationCacheBonesContext& Context)
{
	const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
	const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
	const int32 NumBones = Bones.GetCompactPoseNumBones();

	auto CompactOf = [&](FName Name)
	{
		const int32 MeshIndex = Ref.FindBoneIndex(Name);
		return MeshIndex == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
	};
	// 1 when MeshBone is Root or below it (bIncludeRoot false: strictly below)
	auto IsUnder = [&](int32 MeshBone, int32 Root, bool bIncludeRoot)
	{
		if (MeshBone == Root)
		{
			return bIncludeRoot;
		}
		for (int32 B = Ref.GetParentIndex(MeshBone); B != INDEX_NONE; B = Ref.GetParentIndex(B))
		{
			if (B == Root)
			{
				return true;
			}
		}
		return false;
	};
	auto BuildMask = [&](const TArray<FString>& Roots, TArray<float>& OutMask)
	{
		OutMask.Init(0.f, NumBones);
		for (const FString& RootSpec : Roots)
		{
			const bool bChildrenOnly = RootSpec.StartsWith(TEXT("-"));
			const int32 Root = Ref.FindBoneIndex(FName(*RootSpec.RightChop(bChildrenOnly ? 1 : 0).TrimStartAndEnd()));
			if (Root == INDEX_NONE)
			{
				continue;
			}
			for (int32 C = 0; C < NumBones; ++C)
			{
				const int32 MeshBone = Bones.MakeMeshPoseIndex(FCompactPoseBoneIndex(C)).GetInt();
				if (IsUnder(MeshBone, Root, !bChildrenOnly))
				{
					OutMask[C] = 1.f;
				}
			}
		}
	};

	const RYAnim::FConfig& Config = Proxy->Config;
	for (int32 O = 0; O < RYAnim::NumOverlays; ++O)
	{
		TArray<FString> Roots;
		if (Config.OverlayRoots.IsValidIndex(O))
		{
			Config.OverlayRoots[O].ParseIntoArray(Roots, TEXT(","));
		}
		BuildMask(Roots, OverlayMasks[O]);
	}

	TArray<FString> UpperRoots;
	for (const FName& Name : Config.UpperRoots)
	{
		UpperRoots.Add(Name.ToString());
	}
	TArray<float> UpperFloat;
	BuildMask(UpperRoots, UpperFloat);
	UpperMask.SetNum(NumBones);
	for (int32 C = 0; C < NumBones; ++C)
	{
		UpperMask[C] = UpperFloat[C] > 0.5f ? 1 : 0;
	}

	PelvisIndex = CompactOf(Config.Pelvis);
	for (int32 F = 0; F < 2; ++F)
	{
		FootIndex[F] = CompactOf(Config.Feet[F]);
		const FBoneContainer& BC = Bones;
		KneeIndex[F] = FootIndex[F].IsValid() ? BC.GetParentBoneIndex(FootIndex[F]) : FCompactPoseBoneIndex(INDEX_NONE);
		ThighIndex[F] = KneeIndex[F].IsValid() ? BC.GetParentBoneIndex(KneeIndex[F]) : FCompactPoseBoneIndex(INDEX_NONE);
	}
	for (int32 H = 0; H < 2; ++H)
	{
		const FBoneContainer& BC = Bones;
		HandIndex[H] = CompactOf(Config.Hands[H]);
		ElbowIndex[H] = HandIndex[H].IsValid() ? BC.GetParentBoneIndex(HandIndex[H]) : FCompactPoseBoneIndex(INDEX_NONE);
		ArmIndex[H] = ElbowIndex[H].IsValid() ? BC.GetParentBoneIndex(ElbowIndex[H]) : FCompactPoseBoneIndex(INDEX_NONE);
		TipIndices[H].Reset();
		static const TCHAR* const Roots[3] = { TEXT("Index1"), TEXT("Middle1"), TEXT("Pinky1") };
		for (int32 R = 0; R < 3; ++R)
		{
			PalmIndex[H][R] = CompactOf(FName(*(Config.Hands[H].ToString() + Roots[R])));
		}
		static const TCHAR* const Fingers[FRYHandRig::NumFingers] = { TEXT("Thumb"), TEXT("Index"), TEXT("Middle"), TEXT("Ring"), TEXT("Pinky") };
		FingerIndex[H].Reset();
		for (int32 F = 0; F < FRYHandRig::NumFingers; ++F)
		{
			for (int32 J = 0; J < 3; ++J)
			{
				FingerIndex[H].Add(CompactOf(FName(*FString::Printf(TEXT("%s%s%d"), *Config.Hands[H].ToString(), Fingers[F], J + 1))));
			}
		}
		if (HandIndex[H].IsValid())
		{
			for (const TCHAR* Tip : { TEXT("Middle4"), TEXT("Pinky4"), TEXT("Thumb4") })
			{
				const FCompactPoseBoneIndex Index = CompactOf(FName(*(Config.Hands[H].ToString() + Tip)));
				if (Index.IsValid())
				{
					TipIndices[H].Add(Index);
				}
			}
		}
	}
	for (int32 H = 0; H < 2; ++H)
	{
		PushHandIndex[H] = CompactOf(Config.PushHands[H]);
	}
	AimIndices.Reset();
	for (const FName& Name : Config.AimBones)
	{
		const FCompactPoseBoneIndex Index = CompactOf(Name);
		if (Index.IsValid())
		{
			AimIndices.Add(Index);
		}
	}
	SpineRest = FTransform::Identity;
	if (AimIndices.Num() > 0)
	{
		const FBoneContainer& BC = Bones;
		for (FCompactPoseBoneIndex Bone = AimIndices[0]; Bone.IsValid(); Bone = BC.GetParentBoneIndex(Bone))
		{
			SpineRest = SpineRest * BC.GetRefPoseTransform(Bone);
		}
	}
	SpineIndices.Reset();
	for (const FName& Name : Config.Spine)
	{
		const FCompactPoseBoneIndex Index = CompactOf(Name);
		if (Index.IsValid())
		{
			SpineIndices.Add(Index);
		}
	}
}

void FAnimNode_RYCharacter::SetState(ERYAnimState State, int32 Act, float InBlendTime)
{
	Current = State;
	CurrentAct = Act;
	StateTime = 0.f;
	BlendTime = FMath::Max(0.01f, InBlendTime);
	Proxy->EnteredStates.Add(State);

	// Locomotion keeps its cycle when it comes back; clip states restart
	int32 Existing = INDEX_NONE;
	if (State == ERYAnimState::Locomotion)
	{
		Existing = Layers.IndexOfByPredicate([](const FLayer& L) { return L.State == ERYAnimState::Locomotion; });
	}
	FLayer NewLayer{ State, Act, 0.f, 0.f };
	if (Existing != INDEX_NONE)
	{
		NewLayer = Layers[Existing];
		Layers.RemoveAt(Existing);
	}
	Layers.Add(NewLayer);

	// Keep at most three poses in the crossfade: drop the faintest older one
	while (Layers.Num() > 3)
	{
		int32 Faintest = 0;
		for (int32 I = 1; I < Layers.Num() - 1; ++I)
		{
			if (Layers[I].Weight < Layers[Faintest].Weight)
			{
				Faintest = I;
			}
		}
		Layers.RemoveAt(Faintest);
	}
}

float FAnimNode_RYCharacter::LayerWeight(ERYAnimState State) const
{
	float W = 0.f;
	for (const FLayer& L : Layers)
	{
		if (L.State == State)
		{
			W += L.Weight;
		}
	}
	return W;
}

void FAnimNode_RYCharacter::UpdateStateMachine(float DeltaTime)
{
	const FRYAnimInputs& In = Proxy->Inputs;
	const RYAnim::FConfig& Config = Proxy->Config;
	auto Duration = [&](ERYAnimState S) { return Config.States[static_cast<int32>(S)].GetDuration(); };
	auto Has = [&](ERYAnimState S) { return Config.States[static_cast<int32>(S)].Anim != nullptr; };

	StateTime += DeltaTime;
	if (In.bInAir)
	{
		AirTime += DeltaTime;
	}
	else
	{
		if (AirTime > 0.f)
		{
			LastAirTime = AirTime;
		}
		AirTime = 0.f;
	}

	const bool bStanding = Speed < 15.f;
	const bool bGroundedState = Current == ERYAnimState::Locomotion || Current == ERYAnimState::Land
		|| Current == ERYAnimState::HandsUp || Current == ERYAnimState::Act || Current == ERYAnimState::Push;

	// Knockdown (tased, fainted) wins over everything
	if (In.bKnockedDown)
	{
		if (In.bGettingUp && Has(ERYAnimState::KnockGetUp))
		{
			if (Current != ERYAnimState::KnockGetUp)
			{
				SetState(ERYAnimState::KnockGetUp, INDEX_NONE, 0.15f);
			}
		}
		else if (Current == ERYAnimState::KnockFall)
		{
			if (StateTime >= Duration(ERYAnimState::KnockFall))
			{
				SetState(ERYAnimState::KnockLying, INDEX_NONE, 0.15f);
			}
		}
		else if (Current != ERYAnimState::KnockLying && Has(ERYAnimState::KnockFall))
		{
			SetState(ERYAnimState::KnockFall, INDEX_NONE, 0.1f);
		}
		return;
	}

	// F5-05: seated (attached to a seat, no walking)
	{
		const ERYAnimState SitState = In.SeatPose == 16 ? ERYAnimState::GymBench : In.SeatPose == 15 ? ERYAnimState::GymDips : In.SeatPose == 14 ? ERYAnimState::GymPullUp : In.SeatPose == 13 ? ERYAnimState::SitOkey : In.SeatPose == 12 ? ERYAnimState::SitRideBack : In.SeatPose == 11 ? ERYAnimState::SitRideFront : In.SeatPose == 10 ? ERYAnimState::SitDrive : In.SeatPose == 9 ? ERYAnimState::SitBar : In.SeatPose == 8 ? ERYAnimState::SitSofa : In.SeatPose == 7 ? ERYAnimState::SitCards : In.SeatPose == 6 ? ERYAnimState::LieBed : In.SeatPose == 5 ? ERYAnimState::SitToilet : In.SeatPose == 3 ? ERYAnimState::SitStool : In.SeatPose == 2 ? ERYAnimState::SitBoat : ERYAnimState::SitRocket;
		if (In.SeatPose != 0 && In.SeatPose != 4 && Has(SitState)) // 4 = stands on a step (G-45)
		{
			if (Current != SitState)
			{
				SetState(SitState, INDEX_NONE, 0.3f);
			}
			return;
		}
		if (Current == ERYAnimState::SitRocket || Current == ERYAnimState::SitBoat || Current == ERYAnimState::SitStool
			|| Current == ERYAnimState::SitToilet || Current == ERYAnimState::LieBed || Current == ERYAnimState::SitCards
			|| Current == ERYAnimState::SitSofa || Current == ERYAnimState::SitBar
			|| Current == ERYAnimState::SitDrive || Current == ERYAnimState::SitRideFront || Current == ERYAnimState::SitRideBack
			|| Current == ERYAnimState::SitOkey || IsGym(Current))
		{
			SetState(ERYAnimState::Locomotion, INDEX_NONE, 0.3f);
			return;
		}
	}

	// Guards: tripped on the ground, then standing up
	if (In.DownPhase == 1 && Has(ERYAnimState::Trip))
	{
		if (Current != ERYAnimState::Trip)
		{
			SetState(ERYAnimState::Trip, INDEX_NONE, 0.12f);
		}
		return;
	}
	if (In.DownPhase == 2 && Has(ERYAnimState::StandUp))
	{
		if (Current != ERYAnimState::StandUp)
		{
			SetState(ERYAnimState::StandUp, INDEX_NONE, 0.2f);
		}
		return;
	}

	// F4-07: swimming
	if (In.bSwimming && Has(ERYAnimState::Swim))
	{
		if (Current != ERYAnimState::Swim)
		{
			SetState(ERYAnimState::Swim, INDEX_NONE, 0.3f);
		}
		return;
	}
	if (Current == ERYAnimState::Swim)
	{
		SetState(In.bInAir && Has(ERYAnimState::InAir) ? ERYAnimState::InAir : ERYAnimState::Locomotion, INDEX_NONE, 0.25f);
		return;
	}

	// Let a get-up or stand-up finish before moving on
	if ((Current == ERYAnimState::KnockGetUp && StateTime < Duration(ERYAnimState::KnockGetUp))
		|| (Current == ERYAnimState::StandUp && StateTime < Duration(ERYAnimState::StandUp)))
	{
		return;
	}

	if (In.bInAir)
	{
		if (bGroundedState || Current == ERYAnimState::KnockGetUp || Current == ERYAnimState::StandUp)
		{
			if (In.LocalVelocity.Z > 100.f && Has(ERYAnimState::JumpStart))
			{
				SetState(ERYAnimState::JumpStart, INDEX_NONE, 0.08f);
			}
			else if (AirTime > Config.FallDelay && Has(ERYAnimState::InAir))
			{
				SetState(ERYAnimState::InAir, INDEX_NONE, 0.25f);
			}
		}
		else if (Current == ERYAnimState::JumpStart && StateTime >= Duration(ERYAnimState::JumpStart))
		{
			SetState(ERYAnimState::InAir, INDEX_NONE, 0.15f);
		}
		return;
	}

	if (Current == ERYAnimState::JumpStart || Current == ERYAnimState::InAir)
	{
		if (LastAirTime >= Config.LandAfter && Has(ERYAnimState::Land))
		{
			SetState(ERYAnimState::Land, INDEX_NONE, 0.06f);
		}
		else
		{
			SetState(ERYAnimState::Locomotion, INDEX_NONE, 0.15f);
		}
		return;
	}
	if (Current == ERYAnimState::Land)
	{
		if (StateTime >= Duration(ERYAnimState::Land) || (Speed > 250.f && StateTime > 0.12f))
		{
			SetState(ERYAnimState::Locomotion, INDEX_NONE, 0.2f);
		}
		return;
	}

	ERYAnimState Desired = ERYAnimState::Locomotion;
	int32 DesiredAct = INDEX_NONE;
	if (In.bHandsUp && bStanding && Has(ERYAnimState::HandsUp))
	{
		Desired = ERYAnimState::HandsUp;
	}
	else if (In.bPushing && Config.bPushMove && Has(ERYAnimState::Push))
	{
		Desired = ERYAnimState::Push;
	}
	else if (bStanding && Config.Acts.IsValidIndex(In.ActIndex) && Config.Acts[In.ActIndex].Anim)
	{
		Desired = ERYAnimState::Act;
		DesiredAct = In.ActIndex;
	}
	if (Desired != Current || DesiredAct != CurrentAct)
	{
		const bool bFromGround = Current == ERYAnimState::KnockGetUp || Current == ERYAnimState::StandUp;
		SetState(Desired, DesiredAct, bFromGround ? 0.3f : 0.25f);
	}
}

void FAnimNode_RYCharacter::UpdateLocomotion(float DeltaTime)
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const int32 NumMoving = Config.Moving.Num();
	MoveWeights.SetNumZeroed(NumMoving);
	for (float& W : MoveWeights)
	{
		W = 0.f;
	}
	IdleWeight = 1.f;
	IdleTime += DeltaTime;
	if (NumMoving == 0)
	{
		return;
	}

	// Cycle seconds come from the blend so the planted foot moves at ground speed
	const float V = Speed;
	float Cycle = Config.Moving[0].Length;
	const RYAnim::FMoveSample& First = Config.Moving[0];
	const RYAnim::FMoveSample& Last = Config.Moving.Last();
	if (V <= First.Speed)
	{
		const float A = V / FMath::Max(1.f, First.Speed);
		IdleWeight = 1.f - A;
		MoveWeights[0] = A;
	}
	else if (V >= Last.Speed)
	{
		IdleWeight = 0.f;
		MoveWeights.Last() = 1.f;
		Cycle = Last.Length * Last.Speed / FMath::Max(1.f, V);
	}
	else
	{
		IdleWeight = 0.f;
		int32 I = 0;
		while (I + 2 < NumMoving && V >= Config.Moving[I + 1].Speed)
		{
			++I;
		}
		const RYAnim::FMoveSample& A = Config.Moving[I];
		const RYAnim::FMoveSample& B = Config.Moving[I + 1];
		const float StrideA = A.Speed * A.Length;
		const float StrideB = B.Speed * B.Length;
		const float Den = (StrideB - StrideA) - V * (B.Length - A.Length);
		float WB = Den > 1e-3f ? (V * A.Length - StrideA) / Den : (V - A.Speed) / FMath::Max(1.f, B.Speed - A.Speed);
		WB = FMath::Clamp(WB, 0.f, 1.f);
		MoveWeights[I] = 1.f - WB;
		MoveWeights[I + 1] = WB;
		Cycle = (1.f - WB) * A.Length + WB * B.Length;
	}

	// G-280: small steps on the spot while the feet turn after the body
	if (TurnStep > 0.01f)
	{
		const float Step = 0.4f * TurnStep * IdleWeight;
		IdleWeight -= Step;
		MoveWeights[0] += Step;
	}

	if (IdleWeight >= 0.999f)
	{
		return;
	}

	const float PrevPhase = Phase;
	Phase += (bBackward ? -1.f : 1.f) * DeltaTime / FMath::Max(0.05f, Cycle);

	// Touch-downs in this frame (left at phase 0, right at RightPlantRel)
	if (IdleWeight < 0.7f && V > 30.f && LayerWeight(ERYAnimState::Locomotion) > 0.5f && CrouchWeight < 0.5f)
	{
		const float Marks[2] = { 0.f, Config.RightPlantRel };
		for (int32 M = 0; M < 2; ++M)
		{
			if (FMath::FloorToInt(PrevPhase - Marks[M]) != FMath::FloorToInt(Phase - Marks[M]))
			{
				Proxy->PendingPlants.Add(M == 0);
			}
		}
	}
	Phase -= FMath::FloorToFloat(Phase);
}

void FAnimNode_RYCharacter::UpdateWeight(float DeltaTime)
{
	const FRYAnimInputs& In = Proxy->Inputs;
	if (DeltaTime <= KINDA_SMALL_NUMBER)
	{
		return;
	}
	const FVector2D Velocity(In.LocalVelocity.X, In.LocalVelocity.Y);
	float Turned = bBodyYawKnown ? FMath::FindDeltaAngleDegrees(LastBodyYaw, In.BodyYaw) : 0.f;
	if (FMath::Abs(Turned) > 90.f)
	{
		Turned = 0.f; // put somewhere else, not turned
	}
	LastBodyYaw = In.BodyYaw;
	bBodyYawKnown = true;
	TurnRate = FMath::FInterpTo(TurnRate, Turned / DeltaTime, DeltaTime, 10.f);

	// Feet of a standing body
	const bool bStands = Current == ERYAnimState::Locomotion && Speed < 15.f && !In.bInAir;
	if (bStands)
	{
		StandYaw = FMath::Clamp(StandYaw - Turned, -70.f, 70.f);
		StillTime = FMath::Abs(Turned) / DeltaTime > 12.f ? 0.f : StillTime + DeltaTime;
		if (FMath::Abs(StandYaw) > 50.f || (StillTime > 0.35f && FMath::Abs(StandYaw) > 14.f))
		{
			bSteppingRound = true;
		}
		if (bSteppingRound)
		{
			StandYaw = FMath::FInterpConstantTo(StandYaw, 0.f, DeltaTime, 170.f + FMath::Abs(TurnRate));
			bSteppingRound = FMath::Abs(StandYaw) > 2.f;
		}
	}
	else
	{
		bSteppingRound = false;
		StillTime = 0.f;
		StandYaw = FMath::FInterpTo(StandYaw, 0.f, DeltaTime, 10.f);
	}
	TurnStep = FMath::FInterpConstantTo(TurnStep, bSteppingRound ? 1.f : 0.f, DeltaTime, 6.f);

	// Weight: forward when he sets off, back when he brakes, into the bend when he runs round one
	float WantForward = 0.f;
	float WantSide = 0.f;
	if (!In.bInAir && Current == ERYAnimState::Locomotion)
	{
		const FVector2D Accel = (Velocity - LastVelocity) / DeltaTime;
		WantForward = FMath::Clamp(static_cast<float>(Accel.X) * 0.006f, -7.f, 8.f) + FMath::Clamp((static_cast<float>(Velocity.X) - 420.f) * 0.018f, 0.f, 4.f);
		const float MaxSide = FMath::Clamp(Speed * 0.0125f, 0.f, 8.f); // a walker hardly leans
		WantSide = FMath::Clamp(static_cast<float>(Velocity.X) * FMath::DegreesToRadians(TurnRate) * 0.009f + static_cast<float>(Accel.Y) * 0.004f, -MaxSide, MaxSide);
	}
	LastVelocity = Velocity;
	LeanForward = FMath::FInterpTo(LeanForward, WantForward, DeltaTime, 7.f);
	LeanSide = FMath::FInterpTo(LeanSide, WantSide, DeltaTime, 6.f);

	// Knees give when he comes down, then push him up again (a damped spring)
	if (In.bInAir)
	{
		FallSpeed = FMath::Max(0.f, -static_cast<float>(In.LocalVelocity.Z));
	}
	else if (bWasInAir && FallSpeed > 150.f)
	{
		LandDipSpeed -= FMath::Min(FallSpeed * 0.28f, 190.f);
	}
	bWasInAir = In.bInAir;
	float Left = FMath::Min(DeltaTime, 0.1f);
	while (Left > 0.f)
	{
		const float Dt = FMath::Min(Left, 1.f / 120.f);
		Left -= Dt;
		LandDipSpeed += (-190.f * LandDip - 22.f * LandDipSpeed) * Dt;
		LandDip = FMath::Clamp(LandDip + LandDipSpeed * Dt, -10.f, 1.5f);
	}
}

void FAnimNode_RYCharacter::ApplyLean(FPoseContext& Out) const
{
	const float W = LayerWeight(ERYAnimState::Locomotion);
	if (W < 0.01f || SpineIndices.Num() == 0 || !PelvisIndex.IsValid() || (FMath::Abs(LeanForward) < 0.2f && FMath::Abs(LeanSide) < 0.2f))
	{
		return;
	}
	const FVector Right = Proxy->Inputs.AimAxis.GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Forward = FVector::CrossProduct(Right, FVector::UpVector);
	const FQuat Side(Forward, FMath::DegreesToRadians(-0.5f * LeanSide * W));
	TurnBone(Out.Pose, PelvisIndex, Side);
	TurnBone(Out.Pose, SpineIndices[0], Side * FQuat(Right, FMath::DegreesToRadians(LeanForward * W)));
}

void FAnimNode_RYCharacter::Update_AnyThread(const FAnimationUpdateContext& Context)
{
	const float DeltaTime = Context.GetDeltaTime();
	const FRYAnimInputs& In = Proxy->Inputs;
	const RYAnim::FConfig& Config = Proxy->Config;

	// Upper-body slot weights (same bookkeeping as an AnimGraph slot node)
	Context.AnimInstanceProxy->GetSlotWeight(URYCharacterAnimInstance::UpperBodySlotName, UpperSlotWeight, UpperSourceWeight, UpperTotalWeight);
	Context.AnimInstanceProxy->UpdateSlotNodeWeight(URYCharacterAnimInstance::UpperBodySlotName, UpperSlotWeight, Context.GetFinalBlendWeight());

	const float Ground = FVector2D(In.LocalVelocity.X, In.LocalVelocity.Y).Size();
	Speed = FMath::FInterpTo(Speed, Ground, DeltaTime, 12.f);
	if (Ground < 1.f && Speed < 2.f)
	{
		Speed = 0.f;
	}

	UpdateStateMachine(DeltaTime);

	// Crossfade weights: the newest layer rises, the others share what is left
	for (FLayer& L : Layers)
	{
		L.Time += DeltaTime;
	}
	if (Layers.Num() > 0)
	{
		FLayer& Active = Layers.Last();
		Active.Weight = FMath::Min(1.f, Active.Weight + DeltaTime / BlendTime);
		float Others = 0.f;
		for (int32 I = 0; I < Layers.Num() - 1; ++I)
		{
			Others += Layers[I].Weight;
		}
		const float Scale = Others > KINDA_SMALL_NUMBER ? (1.f - Active.Weight) / Others : 0.f;
		for (int32 I = Layers.Num() - 2; I >= 0; --I)
		{
			Layers[I].Weight *= Scale;
			if (Layers[I].Weight < 0.001f)
			{
				Layers.RemoveAt(I);
			}
		}
		if (Layers.Num() == 1)
		{
			Layers[0].Weight = 1.f;
		}
	}

	// Move direction: forward and sideways turn the hips, mostly-backward plays the cycle in reverse
	float TargetYaw = 0.f;
	if (Ground > 30.f)
	{
		const float Angle = FMath::RadiansToDegrees(FMath::Atan2(In.LocalVelocity.Y, In.LocalVelocity.X));
		if (!bBackward && FMath::Abs(Angle) > 115.f)
		{
			bBackward = true;
		}
		else if (bBackward && FMath::Abs(Angle) < 95.f)
		{
			bBackward = false;
		}
		TargetYaw = bBackward ? FMath::UnwindDegrees(Angle - 180.f) : Angle;
		TargetYaw = FMath::Clamp(TargetYaw, -Config.MaxHipYaw, Config.MaxHipYaw);
	}
	HipYaw = FMath::FInterpTo(HipYaw, TargetYaw, DeltaTime, 8.f);

	UpdateWeight(DeltaTime);
	UpdateLocomotion(DeltaTime);
	UpdateCrouch(DeltaTime);
	UpdatePush(DeltaTime);
	UpdateSeatHold(DeltaTime);
	ArmsOut = FMath::FInterpTo(ArmsOut, Proxy->Inputs.bArmsOut && !Proxy->Inputs.bKnockedDown ? 1.f : 0.f, DeltaTime, 7.f);
	for (int32 H = 0; H < 2 && Proxy->Inputs.bArmsOut; ++H)
	{
		ArmWay[H] = Proxy->Inputs.ArmWay[H];
		ForearmWay[H] = Proxy->Inputs.ForearmWay[H];
	}
	UpdateFootIK(DeltaTime);

	// Aim pitch shows while upright (not lying, falling over or getting up)
	const float Upright = FMath::Clamp(LayerWeight(ERYAnimState::Locomotion) + LayerWeight(ERYAnimState::JumpStart) + LayerWeight(ERYAnimState::InAir)
		+ LayerWeight(ERYAnimState::Land) + LayerWeight(ERYAnimState::Act) + 0.4f * LayerWeight(ERYAnimState::Push), 0.f, 1.f);
	const float AimShare = In.Overlay == ERYAnimOverlay::SawCut ? 0.3f : 1.f; // he already bends over it
	AimWeight = FMath::FInterpConstantTo(AimWeight, Upright * AimShare, DeltaTime, 4.f);
	AimPitch = FMath::FInterpTo(AimPitch, FMath::Clamp(In.AimPitch, -Config.MaxAimPitch, Config.MaxAimPitch), DeltaTime, 15.f);
	HeadYaw = FMath::FInterpTo(HeadYaw, In.HeadYaw * Upright, DeltaTime, 14.f); // G-337

	// Arm overlays follow the held item, but not while lying, getting up or with hands raised
	const bool bOverlayAllowed = Current == ERYAnimState::Locomotion || Current == ERYAnimState::JumpStart
		|| Current == ERYAnimState::InAir || Current == ERYAnimState::Land
		|| Current == ERYAnimState::SitSofa || Current == ERYAnimState::SitBar // G-100: his glass stays in the hand
		|| Current == ERYAnimState::SitCards || Current == ERYAnimState::SitOkey; // G-142: his cigarette too
	const ERYAnimOverlay UnderDraw = Current == ERYAnimState::SitCards || Current == ERYAnimState::SitOkey ? ERYAnimOverlay::SmokeTable : ERYAnimOverlay::SmokeHold;
	const bool bSmokesAtCards = Current == ERYAnimState::SitCards && (In.Overlay == ERYAnimOverlay::SmokeTable || In.Overlay == ERYAnimOverlay::SmokeDraw);
	for (int32 O = 1; O < RYAnim::NumOverlays; ++O)
	{
		// stays under it, so the arms never dip on the way
		const bool bUnder = (O == static_cast<int32>(ERYAnimOverlay::VacuumHold) && In.Overlay == ERYAnimOverlay::VacuumSuck)
			|| (O == static_cast<int32>(ERYAnimOverlay::SawHold) && In.Overlay == ERYAnimOverlay::SawCut)
			|| (O == static_cast<int32>(UnderDraw) && In.Overlay == ERYAnimOverlay::SmokeDraw)
			|| (O == static_cast<int32>(ERYAnimOverlay::SmokeArm) && bSmokesAtCards);
		const float Target = (bOverlayAllowed && (static_cast<int32>(In.Overlay) == O || bUnder) && Config.Overlays[O]) ? 1.f : 0.f;
		OverlayWeights[O] = FMath::FInterpConstantTo(OverlayWeights[O], Target, DeltaTime, 5.f);
	}
	OverlayTime += DeltaTime;
	HoldWeight = FMath::FInterpConstantTo(HoldWeight, In.bHold && bOverlayAllowed ? 1.f : 0.f, DeltaTime, 6.f);
	UpdatePlay(DeltaTime, bOverlayAllowed || Current == ERYAnimState::SitStool); // G-353
	if (In.bToolPlaced)
	{
		ToolPlace = In.ToolPlace; // kept while the arms come back
		ToolInHand = In.ToolInHand;
		bToolOneHand = In.bToolOneHand;
	}
	PlaceWeight = FMath::FInterpConstantTo(PlaceWeight, In.bToolPlaced && (bOverlayAllowed || (In.bToolOneHand && Current == ERYAnimState::Act)) ? 1.f : 0.f, DeltaTime, 5.f);

	Proxy->State = Current;
	FString Weights = FString::Printf(TEXT("%.2f"), IdleWeight);
	for (float W : MoveWeights)
	{
		Weights += FString::Printf(TEXT(",%.2f"), W);
	}
	Proxy->Debug = FString::Printf(TEXT("State=%s StateTime=%.2f Speed=%.0f W=[%s] Phase=%.3f Backward=%d HipYaw=%.1f Overlay=%d/%.2f Upper=%.2f Layers=%d FootIK=%.2f/%.1f/%.1f/%.1f"),
		RYAnim::StateName(Current), StateTime, Speed, *Weights, Phase, bBackward ? 1 : 0, HipYaw,
		static_cast<int32>(In.Overlay), OverlayWeights[static_cast<int32>(In.Overlay)], UpperSlotWeight, Layers.Num(),
		FootIKWeight, FootOffset[0], FootOffset[1], PelvisOffset);
	Proxy->Debug += FString::Printf(TEXT(" Stand=%.1f/%.2f Lean=%.1f/%.1f Dip=%.1f"), StandYaw, TurnStep, LeanForward, LeanSide, LandDip);
	Proxy->Debug += FString::Printf(TEXT(" Aim=%.1f/%.2f Crouch=%.2f/%.2f"), AimPitch, AimWeight, CrouchWeight, CrouchMoveAlpha);
}

void FAnimNode_RYCharacter::UpdateCrouch(float DeltaTime)
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const bool bHasCrouch = Config.CrouchIdle || Config.bCrouchMove;
	CrouchWeight = FMath::FInterpConstantTo(CrouchWeight, (Proxy->Inputs.bCrouched && bHasCrouch) ? 1.f : 0.f, DeltaTime, 5.f);
	CrouchIdleTime += DeltaTime;
	if (!Config.bCrouchMove)
	{
		CrouchMoveAlpha = 0.f;
		return;
	}
	// Same rule as standing: below the clip's speed it blends with idle at rate 1, above it plays faster
	const RYAnim::FMoveSample& M = Config.CrouchMove;
	CrouchMoveAlpha = Config.CrouchIdle ? FMath::Clamp(Speed / FMath::Max(1.f, M.Speed), 0.f, 1.f) : 1.f;
	if (CrouchMoveAlpha < 0.001f)
	{
		return;
	}
	const float Cycle = Speed > M.Speed ? M.Length * M.Speed / FMath::Max(1.f, Speed) : M.Length;
	const float PrevPhase = CrouchPhase;
	CrouchPhase += (bBackward ? -1.f : 1.f) * DeltaTime / FMath::Max(0.05f, Cycle);
	if (CrouchMoveAlpha > 0.3f && CrouchWeight >= 0.5f && LayerWeight(ERYAnimState::Locomotion) > 0.5f)
	{
		const float Marks[2] = { 0.f, Config.CrouchRightPlantRel };
		for (int32 Mark = 0; Mark < 2; ++Mark)
		{
			if (FMath::FloorToInt(PrevPhase - Marks[Mark]) != FMath::FloorToInt(CrouchPhase - Marks[Mark]))
			{
				Proxy->PendingPlants.Add(Mark == 0);
			}
		}
	}
	CrouchPhase -= FMath::FloorToFloat(CrouchPhase);
}

void FAnimNode_RYCharacter::EvaluateCrouch(FPoseContext& Out) const
{
	const RYAnim::FConfig& Config = Proxy->Config;
	float Acc = 0.f;
	const float IdleW = 1.f - CrouchMoveAlpha;
	if (Config.CrouchIdle && IdleW > 0.001f)
	{
		RYAnim::SampleClip(Config.CrouchIdle, FMath::Fmod(CrouchIdleTime, FMath::Max(0.01f, Config.CrouchIdle->GetPlayLength())), true, Out);
		Acc = IdleW;
	}
	if (Config.bCrouchMove && CrouchMoveAlpha > 0.001f)
	{
		const RYAnim::FMoveSample& M = Config.CrouchMove;
		float Norm = CrouchPhase + M.LeftPlant;
		Norm -= FMath::FloorToFloat(Norm);
		if (Acc <= 0.f)
		{
			RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Out);
			Acc = CrouchMoveAlpha;
		}
		else
		{
			FPoseContext Walk(Out);
			RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Walk);
			RYAnim::AddWeighted(Out, Acc, Walk, CrouchMoveAlpha);
		}
	}
	if (Acc <= 0.f)
	{
		Out.ResetToRefPose();
	}
}

void FAnimNode_RYCharacter::EvaluateLocomotion(FPoseContext& Out) const
{
	if (CrouchWeight >= 0.999f)
	{
		EvaluateCrouch(Out);
		return;
	}
	const RYAnim::FConfig& Config = Proxy->Config;
	float Acc = 0.f;
	FPoseContext Sample(Out);
	if (IdleWeight > 0.001f && Config.Idle)
	{
		RYAnim::SampleClip(Config.Idle, FMath::Fmod(IdleTime, FMath::Max(0.01f, Config.Idle->GetPlayLength())), true, Out);
		Acc = IdleWeight;
	}
	for (int32 I = 0; I < Config.Moving.Num(); ++I)
	{
		if (MoveWeights.IsValidIndex(I) && MoveWeights[I] > 0.001f)
		{
			const RYAnim::FMoveSample& M = Config.Moving[I];
			float Norm = Phase + M.LeftPlant;
			Norm -= FMath::FloorToFloat(Norm);
			if (Acc <= 0.f)
			{
				RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Out);
				Acc = MoveWeights[I];
			}
			else
			{
				RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Sample);
				RYAnim::AddWeighted(Out, Acc, Sample, MoveWeights[I]);
			}
		}
	}
	if (Acc <= 0.f)
	{
		Out.ResetToRefPose();
	}
	if (CrouchWeight > 0.001f)
	{
		FPoseContext Crouched(Out);
		EvaluateCrouch(Crouched);
		float Standing = 1.f - CrouchWeight;
		RYAnim::AddWeighted(Out, Standing, Crouched, CrouchWeight);
	}
}

void FAnimNode_RYCharacter::EvaluateLayer(const FLayer& Layer, FPoseContext& Out) const
{
	const RYAnim::FConfig& Config = Proxy->Config;
	if (Layer.State == ERYAnimState::Locomotion)
	{
		EvaluateLocomotion(Out);
		return;
	}
	if (Layer.State == ERYAnimState::Push)
	{
		EvaluatePush(Layer, Out);
		return;
	}
	const FRYClip* Clip = Layer.State == ERYAnimState::Act
		? (Config.Acts.IsValidIndex(Layer.Act) ? &Config.Acts[Layer.Act] : nullptr)
		: &Config.States[static_cast<int32>(Layer.State)];
	if (!Clip || !Clip->Anim)
	{
		EvaluateLocomotion(Out);
		return;
	}
	const float Time = IsGym(Layer.State) ? FMath::Lerp(Clip->GetStart(), Clip->GetEnd(), SeatScrub) : Clip->TimeAt(Layer.Time);
	RYAnim::SampleClip(Clip->Anim, Time, Clip->bLoop || Clip->bPingPong, Out);
}

void FAnimNode_RYCharacter::ApplyHipYaw(FPoseContext& Out) const
{
	const float Yaw = (HipYaw * (1.f - IdleWeight) + StandYaw) * LayerWeight(ERYAnimState::Locomotion);
	if (FMath::Abs(Yaw) < 0.5f || !PelvisIndex.IsValid())
	{
		return;
	}
	FCompactPose& Pose = Out.Pose;

	// Parents' component transforms before any change (see YawBone)
	const FCompactPoseBoneIndex PelvisParent = Pose.GetParentBoneIndex(PelvisIndex);
	const FTransform PelvisParentCS = PelvisParent.IsValid() ? RYAnim::ComponentSpace(Pose, PelvisParent) : FTransform::Identity;
	TArray<FTransform, TInlineAllocator<4>> SpineParentCS;
	for (const FCompactPoseBoneIndex Spine : SpineIndices)
	{
		SpineParentCS.Add(RYAnim::ComponentSpace(Pose, Pose.GetParentBoneIndex(Spine)));
	}

	RYAnim::YawBone(Pose, PelvisIndex, PelvisParentCS, Yaw);
	// The spine takes the turn back in steps so shoulders and head face the camera again
	const float Shares[3] = { 0.3f, 0.3f, 0.4f };
	float Taken = 0.f;
	for (int32 I = 0; I < SpineIndices.Num(); ++I)
	{
		const float Share = (I == SpineIndices.Num() - 1) ? (1.f - Taken) : Shares[FMath::Min(I, 2)];
		Taken += Share;
		RYAnim::YawBone(Pose, SpineIndices[I], SpineParentCS[I], -Yaw * Share);
	}
}

void FAnimNode_RYCharacter::ApplyOverlays(FPoseContext& Out) const
{
	const RYAnim::FConfig& Config = Proxy->Config;
	for (int32 O = 1; O < RYAnim::NumOverlays; ++O)
	{
		const float W = OverlayWeights[O];
		const UAnimSequence* Anim = Config.Overlays[O];
		if (W <= 0.001f || !Anim || OverlayMasks[O].Num() != Out.Pose.GetNumBones())
		{
			continue;
		}
		FPoseContext Overlay(Out);
		RYAnim::SampleClip(Anim, FMath::Fmod(OverlayTime, FMath::Max(0.01f, Anim->GetPlayLength())), true, Overlay);
		for (FCompactPoseBoneIndex Bone : Out.Pose.ForEachBoneIndex())
		{
			const float Mask = OverlayMasks[O][Bone.GetInt()];
			if (Mask > 0.f)
			{
				Out.Pose[Bone].BlendWith(Overlay.Pose[Bone], W * Mask);
			}
		}
	}
}

void FAnimNode_RYCharacter::ApplyUpperBodySlot(FPoseContext& Out) const
{
	if (UpperSlotWeight <= ZERO_ANIMWEIGHT_THRESH || UpperMask.Num() != Out.Pose.GetNumBones())
	{
		return;
	}
	FPoseContext Slotted(Out);
	const FAnimationPoseData Source(Out);
	FAnimationPoseData Result(Slotted);
	Out.AnimInstanceProxy->SlotEvaluatePose(URYCharacterAnimInstance::UpperBodySlotName, Source, UpperSourceWeight, Result, UpperSlotWeight, UpperTotalWeight);
	for (FCompactPoseBoneIndex Bone : Out.Pose.ForEachBoneIndex())
	{
		if (UpperMask[Bone.GetInt()])
		{
			Out.Pose[Bone] = Slotted.Pose[Bone];
		}
	}
}

void FAnimNode_RYCharacter::UpdateFootIK(float DeltaTime)
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const FRYAnimInputs& In = Proxy->Inputs;
	// Feet on the ground only while standing or moving; airborne and lying poses keep their own legs
	const float Standing = LayerWeight(ERYAnimState::Locomotion) + LayerWeight(ERYAnimState::Land) + LayerWeight(ERYAnimState::HandsUp)
		+ LayerWeight(ERYAnimState::Act) + LayerWeight(ERYAnimState::Push);
	const float Target = (Config.bFootIK && In.bFootGroundValid && !In.bInAir) ? FMath::Clamp(Standing, 0.f, 1.f) : 0.f;
	FootIKWeight = FMath::FInterpConstantTo(FootIKWeight, Target, DeltaTime, 6.f);

	float Lowest = 0.f;
	for (int32 F = 0; F < 2; ++F)
	{
		const float Goal = In.bFootGroundValid ? FMath::Clamp(In.FootGround[F], -Config.FootMaxOffset, Config.FootMaxOffset) : 0.f;
		FootOffset[F] = FMath::FInterpTo(FootOffset[F], Goal, DeltaTime, 14.f);
		Lowest = FMath::Min(Lowest, FootOffset[F]);

		FVector Normal = In.FootNormal[F].GetSafeNormal();
		if (Normal.Z < 0.2f)
		{
			Normal = FVector::UpVector;
		}
		FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector, Normal);
		const float Angle = Tilt.GetAngle();
		const float MaxAngle = FMath::DegreesToRadians(Config.FootMaxTilt);
		if (Angle > MaxAngle)
		{
			Tilt = FQuat::Slerp(FQuat::Identity, Tilt, MaxAngle / Angle);
		}
		FootTilt[F] = FQuat::Slerp(FootTilt[F], Tilt, FMath::Clamp(DeltaTime * 12.f, 0.f, 1.f));
	}
	// The pelvis only goes down, to let the lower foot reach its ground
	PelvisOffset = FMath::FInterpTo(PelvisOffset, Lowest + LandDip - Push.Drop * LayerWeight(ERYAnimState::Push), DeltaTime, LandDip < -0.5f ? 25.f : 10.f);
}

void FAnimNode_RYCharacter::ApplyFootIK(FPoseContext& Out) const
{
	const float W = FootIKWeight;
	if (W <= 0.01f || !PelvisIndex.IsValid())
	{
		return;
	}
	for (int32 F = 0; F < 2; ++F)
	{
		if (!FootIndex[F].IsValid() || !KneeIndex[F].IsValid() || !ThighIndex[F].IsValid())
		{
			return;
		}
	}

	FCSPose<FCompactPose> CS;
	CS.InitPose(Out.Pose);

	// Animated ankle positions before anything moves (component space; its Z is the world's up)
	FVector Ankle[2];
	for (int32 F = 0; F < 2; ++F)
	{
		Ankle[F] = CS.GetComponentSpaceTransform(FootIndex[F]).GetLocation();
	}

	FTransform Pelvis = CS.GetComponentSpaceTransform(PelvisIndex);
	Pelvis.AddToTranslation(FVector(0.f, 0.f, PelvisOffset * W));
	const FBoneTransform PelvisSet(PelvisIndex, Pelvis);
	CS.SafeSetCSBoneTransforms(MakeArrayView(&PelvisSet, 1));

	for (int32 F = 0; F < 2; ++F)
	{
		FTransform Thigh = CS.GetComponentSpaceTransform(ThighIndex[F]);
		FTransform Knee = CS.GetComponentSpaceTransform(KneeIndex[F]);
		FTransform Foot = CS.GetComponentSpaceTransform(FootIndex[F]);
		const FVector Effector = Ankle[F] + FVector(0.f, 0.f, FootOffset[F] * W);
		// Keep the knee bending the way the animation bends it
		const FVector Mid = (Thigh.GetLocation() + Foot.GetLocation()) * 0.5f;
		FVector Bend = Knee.GetLocation() - Mid;
		if (Bend.SizeSquared() < 1.f)
		{
			Bend = FVector(0.f, -1.f, 0.f);
		}
		const FVector Pole = Knee.GetLocation() + Bend.GetSafeNormal() * 40.f;
		const FQuat FootRot = Foot.GetRotation();
		AnimationCore::SolveTwoBoneIK(Thigh, Knee, Foot, Pole, Effector, false, 1.0, 1.0);
		Foot.SetRotation(FQuat::Slerp(FQuat::Identity, FootTilt[F], W) * FootRot);

		const FBoneTransform Leg[3] = { FBoneTransform(ThighIndex[F], Thigh), FBoneTransform(KneeIndex[F], Knee), FBoneTransform(FootIndex[F], Foot) };
		CS.SafeSetCSBoneTransforms(MakeArrayView(Leg, 3));
	}

	FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Out.Pose);
}

void FAnimNode_RYCharacter::KeepHandsAboveGround(FPoseContext& Out) const
{
	constexpr double WristRadius = 4.5, TipRadius = 1.5, MostLift = 30.0; // cm
	for (int32 H = 0; H < 2; ++H)
	{
		if (!HandIndex[H].IsValid() || !ElbowIndex[H].IsValid() || !ArmIndex[H].IsValid())
		{
			continue;
		}
		// Component space: Z is up, the soles stand on 0
		const FTransform HandCS = RYAnim::ComponentSpace(Out.Pose, HandIndex[H]);
		if (HandCS.GetLocation().Z > 40.0)
		{
			continue; // nearly always: no finger reaches the ground from here
		}
		double Lift = WristRadius - HandCS.GetLocation().Z;
		for (const FCompactPoseBoneIndex Tip : TipIndices[H])
		{
			Lift = FMath::Max(Lift, TipRadius - RYAnim::ComponentSpace(Out.Pose, Tip).GetLocation().Z);
		}
		if (Lift <= 0.05)
		{
			continue;
		}

		PutHand(Out, H, HandCS.GetLocation() + FVector(0.0, 0.0, FMath::Min(Lift, MostLift)), HandCS.GetRotation(), true);
	}
}

void FAnimNode_RYCharacter::PutHand(FPoseContext& Out, int32 H, const FVector& WristCS, const FQuat& TurnCS, bool bElbowUp, const FVector* Pole) const
{
	const FCompactPoseBoneIndex ArmParent = Out.Pose.GetParentBoneIndex(ArmIndex[H]);
	const FTransform ParentCS = ArmParent.IsValid() ? RYAnim::ComponentSpace(Out.Pose, ArmParent) : FTransform::Identity;
	FTransform Arm = Out.Pose[ArmIndex[H]] * ParentCS;
	FTransform Elbow = Out.Pose[ElbowIndex[H]] * Arm;
	FTransform Hand = Out.Pose[HandIndex[H]] * Elbow;
	// Keep the elbow on the side where the animation has it, never below the ground
	FVector Bend = Elbow.GetLocation() - (Arm.GetLocation() + Hand.GetLocation()) * 0.5;
	if (bElbowUp)
	{
		Bend.Z = FMath::Max(Bend.Z, 0.0);
	}
	if (Bend.SizeSquared() < 1.0)
	{
		Bend = bElbowUp ? FVector::UpVector : FVector::DownVector;
	}
	if (Pole)
	{
		Bend = *Pole;
	}
	AnimationCore::SolveTwoBoneIK(Arm, Elbow, Hand, Elbow.GetLocation() + Bend.GetSafeNormal() * 40.0, WristCS, false, 1.0, 1.0);
	Hand.SetRotation(TurnCS);

	Out.Pose[ArmIndex[H]] = Arm.GetRelativeTransform(ParentCS);
	Out.Pose[ElbowIndex[H]] = Elbow.GetRelativeTransform(Arm);
	Out.Pose[HandIndex[H]] = Hand.GetRelativeTransform(Elbow);
	Out.Pose[ArmIndex[H]].NormalizeRotation();
	Out.Pose[ElbowIndex[H]].NormalizeRotation();
	Out.Pose[HandIndex[H]].NormalizeRotation();
}

void FAnimNode_RYCharacter::ApplyHold(FPoseContext& Out) const
{
	const FRYAnimInputs& In = Proxy->Inputs;
	Proxy->bPalms = false;
	if (!In.bHold && HoldWeight <= 0.001f)
	{
		return;
	}
	FTransform Wrist[2];
	FVector Palm[2], ToPalm[2], Fingers[2], Out3[2];
	for (int32 H = 0; H < 2; ++H)
	{
		if (!HandIndex[H].IsValid() || !ElbowIndex[H].IsValid() || !ArmIndex[H].IsValid() || !PalmIndex[H][0].IsValid() || !PalmIndex[H][1].IsValid() || !PalmIndex[H][2].IsValid())
		{
			return; // a body without finger bones keeps the clip's hands
		}
		Wrist[H] = RYAnim::ComponentSpace(Out.Pose, HandIndex[H]);
		const FVector Middle = (Out.Pose[PalmIndex[H][1]] * Wrist[H]).GetLocation() - Wrist[H].GetLocation();
		const FVector Across = (Out.Pose[PalmIndex[H][0]] * Wrist[H]).GetLocation() - (Out.Pose[PalmIndex[H][2]] * Wrist[H]).GetLocation();
		Fingers[H] = Middle.GetSafeNormal();
		Out3[H] = (FVector::CrossProduct(Middle, Across) * (H == 0 ? -1.0 : 1.0)).GetSafeNormal(); // out of the palm
		ToPalm[H] = Middle * 0.75 + Out3[H] * (Middle.Size() * 0.28);
		Palm[H] = Wrist[H].GetLocation() + ToPalm[H];
	}
	Proxy->Palms = (Palm[0] + Palm[1]) * 0.5;
	Proxy->bPalms = true;
	if (!In.bHold)
	{
		return; // let go: the clip has the hands again (the overlay fades out by itself)
	}
	for (int32 H = 0; H < 2; ++H)
	{
		const FQuat From = FRotationMatrix::MakeFromXZ(Fingers[H], Out3[H]).ToQuat();
		const FQuat To = FRotationMatrix::MakeFromZX(In.HoldPalm[H], In.HoldFingers[H]).ToQuat();
		const FQuat Turn = FQuat::Slerp(FQuat::Identity, To * From.Inverse(), HoldWeight);
		PutHand(Out, H, FMath::Lerp(Palm[H], In.HoldAt[H], static_cast<double>(HoldWeight)) - Turn.RotateVector(ToPalm[H]), Turn * Wrist[H].GetRotation(), false);
	}
}

void FAnimNode_RYCharacter::ApplyToolPlace(FPoseContext& Out) const
{
	if (PlaceWeight <= 0.001f || !HandIndex[0].IsValid() || !HandIndex[1].IsValid() || !ElbowIndex[0].IsValid() || !ElbowIndex[1].IsValid() || !ArmIndex[0].IsValid() || !ArmIndex[1].IsValid())
	{
		return;
	}
	// Where the right hand has to be for the tool to lie in its place ..
	const FTransform Right = RYAnim::ComponentSpace(Out.Pose, HandIndex[1]);
	const FTransform Left = RYAnim::ComponentSpace(Out.Pose, HandIndex[0]);
	const FQuat Turn = ToolPlace.GetRotation() * ToolInHand.GetRotation().Inverse();
	const FTransform Wanted(Turn, ToolPlace.GetLocation() - Turn.RotateVector(ToolInHand.GetLocation() * Right.GetScale3D()));
	// .. and the left one moves with it as if both were one piece
	const FTransform By = FTransform(Right.GetRotation(), Right.GetLocation()).Inverse() * Wanted;
	const FTransform LeftWanted = FTransform(Left.GetRotation(), Left.GetLocation()) * By;
	const float A = FMath::SmoothStep(0.f, 1.f, PlaceWeight);
	PutHand(Out, 1, FMath::Lerp(Right.GetLocation(), Wanted.GetLocation(), static_cast<double>(A)), FQuat::Slerp(Right.GetRotation(), Turn, A), false);
	if (bToolOneHand)
	{
		return;
	}
	PutHand(Out, 0, FMath::Lerp(Left.GetLocation(), LeftWanted.GetLocation(), static_cast<double>(A)), FQuat::Slerp(Left.GetRotation(), LeftWanted.GetRotation(), A), false);
}

void FAnimNode_RYCharacter::ApplyAim(FPoseContext& Out) const
{
	const float Pitch = AimPitch * AimWeight;
	if (FMath::Abs(Pitch) < 0.3f || AimIndices.Num() == 0)
	{
		return;
	}
	FCompactPose& Pose = Out.Pose;
	// Each bone turns about the sideways axis through itself; lower bones take less, the head the most
	const FVector Axis = Proxy->Inputs.AimAxis.GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector);
	const int32 N = AimIndices.Num();
	float Total = 0.f;
	for (int32 I = 0; I < N; ++I)
	{
		Total += 1.f + I * 0.25f;
	}
	for (int32 I = 0; I < N; ++I)
	{
		const FCompactPoseBoneIndex Bone = AimIndices[I];
		const FCompactPoseBoneIndex Parent = Pose.GetParentBoneIndex(Bone);
		const FTransform ParentCS = Parent.IsValid() ? RYAnim::ComponentSpace(Pose, Parent) : FTransform::Identity;
		FTransform BoneCS = Pose[Bone] * ParentCS;
		const float Share = (1.f + I * 0.25f) / Total;
		// Looking up (+ pitch) leans the chest and head back
		BoneCS.SetRotation(FQuat(Axis, FMath::DegreesToRadians(-Pitch * Share)) * BoneCS.GetRotation());
		Pose[Bone] = BoneCS.GetRelativeTransform(ParentCS);
		Pose[Bone].NormalizeRotation();
	}
}

void FAnimNode_RYCharacter::ApplyHeadYaw(FPoseContext& Out) const
{
	const int32 N = AimIndices.Num();
	if (FMath::Abs(HeadYaw) < 0.3f || N == 0)
	{
		return;
	}
	// G-337: the head takes the most, the neck its part, and the chest follows a little
	FCompactPose& Pose = Out.Pose;
	float Total = 0.f;
	for (int32 I = 0; I < N; ++I)
	{
		Total += FMath::Square(I + 1.f);
	}
	for (int32 I = 0; I < N; ++I)
	{
		const FCompactPoseBoneIndex Bone = AimIndices[I];
		const FCompactPoseBoneIndex Parent = Pose.GetParentBoneIndex(Bone);
		const FTransform ParentCS = Parent.IsValid() ? RYAnim::ComponentSpace(Pose, Parent) : FTransform::Identity;
		FTransform BoneCS = Pose[Bone] * ParentCS;
		BoneCS.SetRotation(FQuat(FVector::UpVector, FMath::DegreesToRadians(HeadYaw * FMath::Square(I + 1.f) / Total)) * BoneCS.GetRotation());
		Pose[Bone] = BoneCS.GetRelativeTransform(ParentCS);
		Pose[Bone].NormalizeRotation();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// G-73: pushing

void FAnimNode_RYCharacter::UpdatePush(float DeltaTime)
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const FRYAnimInputs& In = Proxy->Inputs;
	const float Weight = LayerWeight(ERYAnimState::Push);
	if (!Config.bPushMove || (!In.bPushing && Weight <= 0.f))
	{
		Push.bFresh = true;
		return;
	}
	if (In.bPushing)
	{
		const FVector Forward = In.AimAxis.GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector) ^ FVector::UpVector; // right x up = forward in Unreal's axes
		const FVector Into = FVector(In.PushInto.X, In.PushInto.Y, 0.0).GetSafeNormal(KINDA_SMALL_NUMBER, Forward);
		const float Yaw = FMath::Clamp(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2((Forward ^ Into).Z, Forward | Into))), -75.f, 75.f);
		const FVector Across = FVector::UpVector ^ Into; // to his right
		const FVector Middle = (In.PushRim[0] + In.PushRim[1]) * 0.5;
		const float Height = static_cast<float>(Middle.Z);
		const FVector Shift = Into * FMath::Clamp((Middle | Into) - Config.PushReference.X, -14.0, 34.0) + Across * FMath::Clamp(Middle | Across, -16.0, 16.0);
		const float Lean = FMath::Clamp((static_cast<float>(Config.PushReference.Z) - Height) * 0.6f, -9.f, 38.f) + (In.PushEffort - 0.5f) * 8.f;
		const float Drop = FMath::Clamp((static_cast<float>(Config.PushReference.Z) - Height) * 0.24f, 0.f, 15.f);
		const float Alpha = Push.bFresh ? 1.f : 1.f - FMath::Exp(-9.f * DeltaTime);
		Push.Yaw = FMath::Lerp(Push.Yaw, Yaw, Alpha);
		Push.Shift = FMath::Lerp(Push.Shift, Shift, static_cast<double>(Alpha));
		Push.Lean = FMath::Lerp(Push.Lean, Lean, Alpha);
		Push.Drop = FMath::Lerp(Push.Drop, Drop, Alpha);
		Push.Effort = FMath::Lerp(Push.Effort, In.PushEffort, Alpha);
		Push.Into = Into;
		// The hands do not lag behind the cart; only a new place on it (tub taken off, another corner) is reached for
		for (int32 H = 0; H < 2; ++H)
		{
			const FVector Way = In.PushRim[H] - Push.Rim[H];
			Push.Rim[H] = Push.bFresh || Way.SizeSquared() < 36.0 ? In.PushRim[H] : Push.Rim[H] + Way * (1.0 - FMath::Exp(-14.0 * DeltaTime));
		}
		Push.bFresh = false;
	}

	// Steps: long and slow under a heavy cart, never small and hurried. Below walking pace he braces instead.
	const RYAnim::FMoveSample& M = Config.PushMove;
	Push.MoveAlpha = FMath::FInterpTo(Push.MoveAlpha, FMath::Clamp((Speed - 8.f) / 30.f, 0.f, 1.f), DeltaTime, 9.f);
	if (Push.MoveAlpha < 0.001f)
	{
		return;
	}
	const float Turned = FMath::DegreesToRadians(Push.Yaw);
	const bool bBack = In.LocalVelocity.X * FMath::Cos(Turned) + In.LocalVelocity.Y * FMath::Sin(Turned) < -5.0; // the cart is stronger
	const float PrevPhase = Push.Phase;
	Push.Phase += (bBack ? -1.f : 1.f) * DeltaTime * FMath::Max(Speed, 18.f) / FMath::Max(1.f, M.Speed * M.Length);
	if (Weight > 0.5f && Push.MoveAlpha > 0.4f)
	{
		const float Marks[2] = { 0.f, Config.PushRightPlantRel };
		for (int32 Mark = 0; Mark < 2; ++Mark)
		{
			if (FMath::FloorToInt(PrevPhase - Marks[Mark]) != FMath::FloorToInt(Push.Phase - Marks[Mark]))
			{
				Proxy->PendingPlants.Add(Mark == 0);
			}
		}
	}
	Push.Phase -= FMath::FloorToFloat(Push.Phase);
}

void FAnimNode_RYCharacter::EvaluatePush(const FLayer& Layer, FPoseContext& Out) const
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const FRYClip& Brace = Config.States[static_cast<int32>(ERYAnimState::Push)];
	float Acc = 0.f;
	if (Push.MoveAlpha < 0.999f)
	{
		RYAnim::SampleClip(Brace.Anim, Brace.TimeAt(Layer.Time), true, Out);
		Acc = 1.f - Push.MoveAlpha;
	}
	if (Push.MoveAlpha > 0.001f)
	{
		const RYAnim::FMoveSample& M = Config.PushMove;
		float Norm = Push.Phase + M.LeftPlant;
		Norm -= FMath::FloorToFloat(Norm);
		if (Acc <= 0.f)
		{
			RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Out);
		}
		else
		{
			FPoseContext Walk(Out);
			RYAnim::SampleClip(M.Anim, Norm * M.AnimLength, true, Walk);
			RYAnim::AddWeighted(Out, Acc, Walk, Push.MoveAlpha);
		}
	}
}

void FAnimNode_RYCharacter::ApplyPushBody(FPoseContext& Out, FPushHands& Hands) const
{
	const float W = LayerWeight(ERYAnimState::Push);
	if (W <= 0.001f || Push.bFresh || !PelvisIndex.IsValid() || !PushHandIndex[0].IsValid() || !PushHandIndex[1].IsValid())
	{
		return;
	}
	FCompactPose& Pose = Out.Pose;
	Hands.Weight = W;

	// The whole body turns to the cart and stands at the clip's distance from the edge
	Hands.Body = FTransform(FQuat(FVector::UpVector, FMath::DegreesToRadians(Push.Yaw * W)), Push.Shift * W);
	const FCompactPoseBoneIndex Above = Pose.GetParentBoneIndex(PelvisIndex);
	const FTransform AboveCS = Above.IsValid() ? RYAnim::ComponentSpace(Pose, Above) : FTransform::Identity;
	Pose[PelvisIndex] = (Pose[PelvisIndex] * AboveCS * Hands.Body).GetRelativeTransform(AboveCS);
	Pose[PelvisIndex].NormalizeRotation();
	for (int32 H = 0; H < 2; ++H)
	{
		Hands.Hand[H] = RYAnim::ComponentSpace(Pose, PushHandIndex[H]);
	}

	// Deeper for a low edge or a heavy load; neck and head keep looking up and where he looks
	auto TurnBone = [&Pose](FCompactPoseBoneIndex Bone, const FQuat& Turn)
	{
		const FCompactPoseBoneIndex Parent = Pose.GetParentBoneIndex(Bone);
		const FTransform ParentCS = Parent.IsValid() ? RYAnim::ComponentSpace(Pose, Parent) : FTransform::Identity;
		FTransform BoneCS = Pose[Bone] * ParentCS;
		BoneCS.SetRotation(Turn * BoneCS.GetRotation());
		Pose[Bone] = BoneCS.GetRelativeTransform(ParentCS);
		Pose[Bone].NormalizeRotation();
	};
	const FVector Across = FVector::UpVector ^ Push.Into;
	const float Lean = FMath::DegreesToRadians(Push.Lean * W);
	for (const FCompactPoseBoneIndex Spine : SpineIndices)
	{
		TurnBone(Spine, FQuat(Across, Lean / FMath::Max(1, SpineIndices.Num())));
	}
	int32 NumHead = 0;
	for (const FCompactPoseBoneIndex Bone : AimIndices)
	{
		NumHead += SpineIndices.Contains(Bone) ? 0 : 1;
	}
	for (const FCompactPoseBoneIndex Bone : AimIndices)
	{
		if (!SpineIndices.Contains(Bone))
		{
			TurnBone(Bone, FQuat(FVector::UpVector, FMath::DegreesToRadians(-Push.Yaw * W * 0.75f / NumHead)) * FQuat(Across, -0.6f * Lean / NumHead));
		}
	}
}

void FAnimNode_RYCharacter::ApplyPushHands(FPoseContext& Out, const FPushHands& Hands) const
{
	// A blow with the tool (or any other gesture of the arms) takes them off the cart
	const float Weight = Hands.Weight * (1.f - FMath::Clamp(UpperSlotWeight, 0.f, 1.f));
	if (Weight <= 0.001f)
	{
		return;
	}
	const FVector& Ref = Proxy->Config.PushReference;
	const FVector Into = Push.Into;
	const FVector Across = FVector::UpVector ^ Into;
	FCompactPose& Pose = Out.Pose;
	for (int32 H = 0; H < 2; ++H)
	{
		const FCompactPoseBoneIndex HandBone = PushHandIndex[H];
		const FCompactPoseBoneIndex ElbowBone = Pose.GetParentBoneIndex(HandBone);
		const FCompactPoseBoneIndex ArmBone = ElbowBone.IsValid() ? Pose.GetParentBoneIndex(ElbowBone) : FCompactPoseBoneIndex(INDEX_NONE);
		if (!ArmBone.IsValid())
		{
			continue;
		}
		const FCompactPoseBoneIndex Shoulder = Pose.GetParentBoneIndex(ArmBone);
		const FTransform ShoulderCS = Shoulder.IsValid() ? RYAnim::ComponentSpace(Pose, Shoulder) : FTransform::Identity;
		FTransform Arm = Pose[ArmBone] * ShoulderCS;
		FTransform Elbow = Pose[ElbowBone] * Arm;
		FTransform Hand = Pose[HandBone] * Elbow;

		// The clip's hand, moved with the edge: from where the clip has it to where the cart has it
		const FVector Edge = Hands.Body.TransformPosition(FVector::ZeroVector) + Into * Ref.X + Across * (H == 0 ? -Ref.Y : Ref.Y) + FVector(0.0, 0.0, Ref.Z);
		const FVector Wanted = Hands.Hand[H].GetLocation() + Push.Rim[H] - Edge;
		const FVector Effector = FMath::Lerp(Hand.GetLocation(), Wanted, static_cast<double>(Weight));
		// Elbows stay on the side where the clip has them: a little out and down
		FVector Bend = Elbow.GetLocation() - (Arm.GetLocation() + Hand.GetLocation()) * 0.5;
		Bend = Bend.GetSafeNormal() + Across * (H == 0 ? -0.35 : 0.35) - FVector(0.0, 0.0, 0.5);
		const FQuat Turn = FQuat::Slerp(Hand.GetRotation(), Hands.Hand[H].GetRotation(), Weight);
		AnimationCore::SolveTwoBoneIK(Arm, Elbow, Hand, Elbow.GetLocation() + Bend.GetSafeNormal() * 40.0, Effector, false, 1.0, 1.0);
		Hand.SetRotation(Turn);

		Pose[ArmBone] = Arm.GetRelativeTransform(ShoulderCS);
		Pose[ElbowBone] = Elbow.GetRelativeTransform(Arm);
		Pose[HandBone] = Hand.GetRelativeTransform(Elbow);
		Pose[ArmBone].NormalizeRotation();
		Pose[ElbowBone].NormalizeRotation();
		Pose[HandBone].NormalizeRotation();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// G-102: hands that hold on in a seat

void FAnimNode_RYCharacter::TurnBone(FCompactPose& Pose, FCompactPoseBoneIndex Bone, const FQuat& TurnCS)
{
	const FCompactPoseBoneIndex Parent = Pose.GetParentBoneIndex(Bone);
	const FTransform ParentCS = Parent.IsValid() ? RYAnim::ComponentSpace(Pose, Parent) : FTransform::Identity;
	FTransform BoneCS = Pose[Bone] * ParentCS;
	BoneCS.SetRotation(TurnCS * BoneCS.GetRotation());
	Pose[Bone] = BoneCS.GetRelativeTransform(ParentCS);
	Pose[Bone].NormalizeRotation();
}

void FAnimNode_RYCharacter::UpdateSeatHold(float DeltaTime)
{
	const FRYAnimInputs& In = Proxy->Inputs;
	SeatHold.Pulls = FMath::FInterpConstantTo(SeatHold.Pulls, In.bPulls && !In.bKnockedDown ? 1.f : 0.f, DeltaTime, In.bPulls ? 9.f : 3.5f); // G-365
	if (In.SeatPose >= 14)
	{
		SeatScrub = FMath::Clamp(In.SeatScrub, 0.f, 1.f);
	}
	if (!In.bGrip[0] && !In.bGrip[1])
	{
		return; // on his way out: the last ones stay until the pose has faded
	}
	for (int32 H = 0; H < 2; ++H)
	{
		SeatHold.bOn[H] = In.bGrip[H];
		SeatHold.At[H] = In.GripAt[H];
		SeatHold.Thumb[H] = In.GripThumb[H].GetSafeNormal(KINDA_SMALL_NUMBER, FVector::UpVector);
	}
	SeatHold.Slide = In.GripSlide;
	SeatHold.Steer = In.Steer;
}

void FAnimNode_RYCharacter::ApplyArmsOut(FPoseContext& Out) const
{
	if (ArmsOut <= 0.002f || ArmWay[0].IsZero())
	{
		return;
	}
	for (int32 H = 0; H < 2; ++H)
	{
		if (!HandIndex[H].IsValid() || !ElbowIndex[H].IsValid() || !ArmIndex[H].IsValid())
		{
			return;
		}
		auto Point = [&](FCompactPoseBoneIndex Bone, FCompactPoseBoneIndex Next, const FVector& To)
		{
			const FVector Is = (RYAnim::ComponentSpace(Out.Pose, Next).GetLocation() - RYAnim::ComponentSpace(Out.Pose, Bone).GetLocation()).GetSafeNormal();
			TurnBone(Out.Pose, Bone, FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Is, To.GetSafeNormal()), ArmsOut));
		};
		Point(ArmIndex[H], ElbowIndex[H], ArmWay[H]);
		Point(ElbowIndex[H], HandIndex[H], ForearmWay[H]);
	}
}

void FAnimNode_RYCharacter::ApplySeatHold(FPoseContext& Out) const
{
	const RYAnim::FConfig& Config = Proxy->Config;
	const float Drives = LayerWeight(ERYAnimState::SitDrive);
	const float Beside = LayerWeight(ERYAnimState::SitRideFront);
	// Any other gesture of the arms takes them off
	const float Pulls = FMath::SmoothStep(0.f, 1.f, SeatHold.Pulls) * LayerWeight(ERYAnimState::SitBar); // G-365
	const float Weight = (Pulls + Drives + Beside + LayerWeight(ERYAnimState::SitRideBack) + LayerWeight(ERYAnimState::GymPullUp) + LayerWeight(ERYAnimState::GymDips) + LayerWeight(ERYAnimState::GymBench)) * (1.f - FMath::Clamp(UpperSlotWeight, 0.f, 1.f));
	if (Weight <= 0.001f || !Config.bFist || !HandIndex[0].IsValid() || !HandIndex[1].IsValid() || !ElbowIndex[0].IsValid() || !ElbowIndex[1].IsValid() || !ArmIndex[0].IsValid() || !ArmIndex[1].IsValid())
	{
		return;
	}
	FCompactPose& Pose = Out.Pose;

	// His arms are short: the chest and the shoulder blades go along with the wheel, the head stays ahead of them (Sitter.trunk in build_tuktuk_anims_g102.py)
	if (const float Steer = SeatHold.Steer * Drives; FMath::Abs(Steer) > 0.003f && AimIndices.Num() == 5)
	{
		static constexpr double Share[5] = { 5.0, 5.0, 4.0, -3.85, -3.15 };
		for (int32 I = 0; I < 5; ++I)
		{
			TurnBone(Pose, AimIndices[I], FQuat(FVector::UpVector, FMath::DegreesToRadians(Share[I] * Steer)));
		}
		for (int32 H = 0; H < 2; ++H)
		{
			if (const FCompactPoseBoneIndex Blade = Pose.GetParentBoneIndex(ArmIndex[H]); Blade.IsValid())
			{
				TurnBone(Pose, Blade, FQuat(FVector::UpVector, FMath::DegreesToRadians(18.0 * Steer)));
			}
		}
	}

	// G-365: his arms are short, so he leans over to a lever that is too far; the head stays up
	if (Pulls > 0.003f && AimIndices.Num() == 5)
	{
		const FVector Shoulder = RYAnim::ComponentSpace(Pose, ArmIndex[1]).GetLocation(), Elbow = RYAnim::ComponentSpace(Pose, ElbowIndex[1]).GetLocation();
		const double Reach = FVector::Dist(Shoulder, Elbow) + FVector::Dist(Elbow, RYAnim::ComponentSpace(Pose, HandIndex[1]).GetLocation());
		const double Lean = FMath::Clamp((FVector::Dist(Shoulder, SeatHold.At[1]) - 0.95 * Reach) * 1.6, 0.0, 30.0) * Pulls;
		const FVector Axis = Proxy->Inputs.AimAxis.GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector);
		static constexpr double Share[5] = { 0.4, 0.35, 0.25, -0.35, -0.35 };
		for (int32 I = 0; I < 5; ++I)
		{
			TurnBone(Pose, AimIndices[I], FQuat(Axis, FMath::DegreesToRadians(Share[I] * Lean)));
		}
	}

	for (int32 H = 0; H < 2; ++H)
	{
		const FTransform Arm = RYAnim::ComponentSpace(Pose, ArmIndex[H]);
		const FTransform Elbow = Pose[ElbowIndex[H]] * Arm;
		const FTransform Hand = Pose[HandIndex[H]] * Elbow;
		if (!SeatHold.bOn[H])
		{
			if (H == 0 && Beside > 0.f && Config.KneeDrop > 0.f)
			{
				PutHand(Out, H, Hand.GetLocation() - FVector(0.0, 0.0, Config.KneeDrop * Beside), Hand.GetRotation(), false);
			}
			continue;
		}
		const FTransform& Fist = Config.Fist[H];
		const FVector InHand = Fist.GetLocation() * Hand.GetScale3D();
		const FQuat FistInv = Fist.GetRotation().Inverse();
		const FVector FistAt = Hand.GetLocation() + Hand.GetRotation().RotateVector(InHand);
		const FQuat FistTurn = Hand.GetRotation() * Fist.GetRotation();

		// How far the clip has the hand rolled round the bar, against its forearm: that stays, whatever the bar does
		const FVector ClipThumb = FistTurn.GetAxisZ(), ClipKnuckles = FistTurn.GetAxisX();
		const FVector ClipWay = FVector::VectorPlaneProject(FistAt - Elbow.GetLocation(), ClipThumb);
		const double Roll = FMath::Atan2((ClipWay ^ ClipKnuckles) | ClipThumb, ClipWay | ClipKnuckles);

		const FVector& Thumb = SeatHold.Thumb[H];
		const FVector At = SeatHold.At[H] + Thumb * FMath::Clamp((FistAt - SeatHold.At[H]) | Thumb, -static_cast<double>(SeatHold.Slide), static_cast<double>(SeatHold.Slide));

		// The knuckles go on from the forearm as far as the bar allows; where the elbow is depends on that again
		const double Upper = FVector::Dist(Arm.GetLocation(), Elbow.GetLocation()), Lower = FVector::Dist(Elbow.GetLocation(), Hand.GetLocation());
		const FVector Bend = Elbow.GetLocation() - (Arm.GetLocation() + Hand.GetLocation()) * 0.5;
		FVector ElbowAt = Elbow.GetLocation(), Wrist = Hand.GetLocation();
		FQuat Turn = Hand.GetRotation();
		for (int32 I = 0; I < 4; ++I)
		{
			const FVector Knuckles = FQuat(Thumb, Roll).RotateVector(FVector::VectorPlaneProject(At - ElbowAt, Thumb));
			Turn = FRotationMatrix::MakeFromZX(Thumb, Knuckles).ToQuat() * FistInv;
			Wrist = At - Turn.RotateVector(InHand);
			const FVector Way = Wrist - Arm.GetLocation();
			const double Far = FMath::Clamp(Way.Size(), 1.0, (Upper + Lower) * 0.999);
			const FVector Line = Way.GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector);
			const double Along = (Upper * Upper - Lower * Lower + Far * Far) / (2.0 * Far);
			ElbowAt = Arm.GetLocation() + Line * Along + FVector::VectorPlaneProject(Bend, Line).GetSafeNormal() * FMath::Sqrt(FMath::Max(0.0, Upper * Upper - Along * Along));
		}

		const FQuat ClipBend = Elbow.GetRotation().Inverse() * Hand.GetRotation();
		PutHand(Out, H, FMath::Lerp(Hand.GetLocation(), Wrist, static_cast<double>(Weight)), FQuat::Slerp(Hand.GetRotation(), Turn, Weight), false);

		// Half of what the hand has turned about the forearm goes to the forearm, so that the wrist is not wrung
		const FTransform ArmNow = RYAnim::ComponentSpace(Pose, ArmIndex[H]);
		FTransform ElbowNow = Pose[ElbowIndex[H]] * ArmNow;
		const FTransform HandNow = Pose[HandIndex[H]] * ElbowNow;
		const FVector Bone = (HandNow.GetLocation() - ElbowNow.GetLocation()).GetSafeNormal(KINDA_SMALL_NUMBER, FVector::ForwardVector);
		const FQuat Over = HandNow.GetRotation() * (ElbowNow.GetRotation() * ClipBend).Inverse();
		const double Twist = FMath::UnwindRadians(2.0 * FMath::Atan2(FVector(Over.X, Over.Y, Over.Z) | Bone, Over.W));
		ElbowNow.SetRotation(FQuat(Bone, Twist * 0.5) * ElbowNow.GetRotation());
		Pose[ElbowIndex[H]] = ElbowNow.GetRelativeTransform(ArmNow);
		Pose[HandIndex[H]] = HandNow.GetRelativeTransform(ElbowNow);
		Pose[ElbowIndex[H]].NormalizeRotation();
		Pose[HandIndex[H]].NormalizeRotation();
	}
}

void FAnimNode_RYCharacter::UpdatePlay(float DeltaTime, bool bAllowed)
{
	const FRYAnimInputs& In = Proxy->Inputs;
	const bool bPlays = In.bPlays && bAllowed && Proxy->Config.HandRig.IsValid();
	const bool bFresh = PlayWeight <= 0.001f;
	PlayWeight = FMath::FInterpConstantTo(PlayWeight, bPlays ? 1.f : 0.f, DeltaTime, 4.f);
	if (!bPlays)
	{
		return;
	}
	for (int32 H = 0; H < 2; ++H)
	{
		PlayAt[H] = In.PlayAt[H];
		for (int32 I = 0; I < FRYHandRig::NumTurns; ++I)
		{
			const FQuat Goal = FRYHandRig::PoseTurn(H, PlayAt[H].Fingers, I);
			PlayTurns[H][I] = bFresh ? Goal : FQuat::Slerp(PlayTurns[H][I], Goal, 1.f - FMath::Exp(-30.f * DeltaTime)).GetNormalized();
		}
	}
}

void FAnimNode_RYCharacter::ApplyPlay(FPoseContext& Out) const
{
	const FRYHandRig& Rig = Proxy->Config.HandRig;
	const float A = FMath::SmoothStep(0.f, 1.f, PlayWeight) * (1.f - FMath::Clamp(UpperSlotWeight, 0.f, 1.f));
	if (A <= 0.001f || !Rig.IsValid() || !HandIndex[0].IsValid() || !HandIndex[1].IsValid() || !ElbowIndex[0].IsValid() || !ElbowIndex[1].IsValid() || !ArmIndex[0].IsValid() || !ArmIndex[1].IsValid())
	{
		return;
	}
	for (int32 H = 0; H < 2; ++H)
	{
		const FRYHandRig::FSide& Side = Rig.Sides[H];
		const FQuat Turn = FRYHandRig::TurnHolding(H, PlayAt[H].Fingers.Pose, PlayAt[H].Thing.GetRotation());
		const FVector Wrist = PlayAt[H].Thing.GetLocation() - Turn.RotateVector(FRYHandRig::HoldCentre(H, PlayAt[H].Fingers));
		const FTransform Hand = RYAnim::ComponentSpace(Out.Pose, HandIndex[H]);
		// G-358: the elbow goes where the wrist stays straight: behind the hand, as far as the arm lets it. A little of it stays below and beside him, so that it is never in his ribs
		const FVector Elbow = Wrist - Turn.RotateVector(Side.Fingers) * Side.LowerLength;
		const FVector Upper = RYAnim::ComponentSpace(Out.Pose, ArmIndex[H]).GetLocation();
		const FVector Beside = H == FRYHandRig::Left ? FVector(0.45, -0.35, -0.82) : FVector(-0.75, -0.55, -0.35); // the body looks along +Y, its left is +X
		const FVector Way = (Wrist - Upper).GetSafeNormal();
		const FVector Pole = FVector::VectorPlaneProject(Elbow - Upper, Way).GetSafeNormal() + FVector::VectorPlaneProject(Beside, Way).GetSafeNormal() * 0.35;
		PutHand(Out, H, FMath::Lerp(Hand.GetLocation(), Wrist, static_cast<double>(A)), FQuat::Slerp(Hand.GetRotation(), (Turn * Rig.Ref[Side.Hand].GetRotation()).GetNormalized(), A), false, &Pole);
		// .. and the forearm rolls with the hand, the upper arm half as much: the skin of the wrist is not wrung out
		{
			const FTransform Parent = RYAnim::ComponentSpace(Out.Pose, Out.Pose.GetParentBoneIndex(ArmIndex[H]));
			FTransform Arm = Out.Pose[ArmIndex[H]] * Parent, Fore = Out.Pose[ElbowIndex[H]] * Arm;
			const FTransform Palm = Out.Pose[HandIndex[H]] * Fore;
			const FVector Along = (Palm.GetLocation() - Fore.GetLocation()).GetSafeNormal();
			const FVector Rests = (Rig.Ref[Side.Hand].GetLocation() - Rig.Ref[Side.ForeArm].GetLocation()).GetSafeNormal();
			const FQuat OnePiece = FQuat::FindBetweenNormals(Turn.RotateVector(Rests), Along) * Turn; // as if hand and forearm were one bone
			const FQuat Is = Fore.GetRotation() * Rig.Ref[Side.ForeArm].GetRotation().Inverse();
			const double Roll = FMath::UnwindRadians((OnePiece * Is.Inverse()).GetTwistAngle(Along));
			const FQuat ForeBy(Along, Roll * 0.7 * A);
			const FQuat ArmBy((Fore.GetLocation() - Arm.GetLocation()).GetSafeNormal(), Roll * 0.3 * A);
			Arm.SetRotation((ArmBy * Arm.GetRotation()).GetNormalized());
			Fore.SetRotation((ForeBy * Fore.GetRotation()).GetNormalized());
			Out.Pose[ArmIndex[H]] = Arm.GetRelativeTransform(Parent);
			Out.Pose[ElbowIndex[H]] = Fore.GetRelativeTransform(Arm);
			Out.Pose[HandIndex[H]] = Palm.GetRelativeTransform(Fore);
			Out.Pose[ArmIndex[H]].NormalizeRotation();
			Out.Pose[ElbowIndex[H]].NormalizeRotation();
			Out.Pose[HandIndex[H]].NormalizeRotation();
		}
		for (int32 F = 0; F < FRYHandRig::NumFingers; ++F)
		{
			for (int32 J = 0; J < 3; ++J)
			{
				if (const FCompactPoseBoneIndex Bone = FingerIndex[H][F * 3 + J]; Bone.IsValid())
				{
					const FQuat Up = Rig.Ref[J == 0 ? Side.Hand : Side.Finger[F][J - 1]].GetRotation();
					const FQuat Bent = (Up.Inverse() * PlayTurns[H][F * 3 + J] * Rig.Ref[Side.Finger[F][J]].GetRotation()).GetNormalized();
					Out.Pose[Bone].SetRotation(FQuat::Slerp(Out.Pose[Bone].GetRotation(), Bent, A).GetNormalized());
				}
			}
		}
	}
}

void FAnimNode_RYCharacter::ApplySmokeDraw(FPoseContext& Out) const
{
	constexpr int32 Draw = static_cast<int32>(ERYAnimOverlay::SmokeDraw);
	const UAnimSequence* Anim = Proxy->Config.Overlays[Draw];
	const float Weight = OverlayWeights[Draw] * (1.f - FMath::Clamp(UpperSlotWeight, 0.f, 1.f));
	if (Weight <= 0.001f || !Anim || AimIndices.Num() != Proxy->Config.AimBones.Num() || !HandIndex[1].IsValid() || !ElbowIndex[1].IsValid() || !ArmIndex[1].IsValid())
	{
		return;
	}
	const FCompactPoseBoneIndex Head = AimIndices.Last();
	FPoseContext Clip(Out);
	RYAnim::SampleClip(Anim, FMath::Fmod(OverlayTime, FMath::Max(0.01f, Anim->GetPlayLength())), true, Clip);
	const FTransform InHead = RYAnim::ComponentSpace(Clip.Pose, HandIndex[1]).GetRelativeTransform(RYAnim::ComponentSpace(Clip.Pose, Head));
	const FTransform Wanted = InHead * RYAnim::ComponentSpace(Out.Pose, Head);
	const FTransform Hand = RYAnim::ComponentSpace(Out.Pose, HandIndex[1]);
	const float A = FMath::SmoothStep(0.f, 1.f, Weight);
	PutHand(Out, 1, FMath::Lerp(Hand.GetLocation(), Wanted.GetLocation(), static_cast<double>(A)), FQuat::Slerp(Hand.GetRotation(), Wanted.GetRotation(), A), false);
}

void FAnimNode_RYCharacter::ApplyArmSpread(FPoseContext& Out) const
{
	const float Wanted = Proxy->Inputs.ArmSpread;
	if (Wanted < 0.5f || !PelvisIndex.IsValid() || !ArmIndex[0].IsValid() || !ArmIndex[1].IsValid())
	{
		return;
	}
	const FVector Shoulders[2] = { RYAnim::ComponentSpace(Out.Pose, ArmIndex[0]).GetLocation(), RYAnim::ComponentSpace(Out.Pose, ArmIndex[1]).GetLocation() };
	const FVector Down = (RYAnim::ComponentSpace(Out.Pose, PelvisIndex).GetLocation() - (Shoulders[0] + Shoulders[1]) * 0.5).GetSafeNormal();
	for (int32 s = 0; s < 2; ++s)
	{
		const FVector Along = (RYAnim::ComponentSpace(Out.Pose, ElbowIndex[s]).GetLocation() - Shoulders[s]).GetSafeNormal();
		const FVector Aside = (Shoulders[s] - Shoulders[1 - s]).GetSafeNormal(); // whatever way the body lies
		const FVector Axis = FVector::CrossProduct(Along, Aside).GetSafeNormal();
		const float Away = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(static_cast<float>(Along | Aside), -1.f, 1.f)));
		// only an arm that hangs beside the belly; one that reaches forward or up has nothing in its way
		const float Turn = FMath::Clamp(Wanted - Away, 0.f, Wanted) * FMath::SmoothStep(0.35f, 0.85f, static_cast<float>(Along | Down));
		if (Turn > 0.1f && !Axis.IsNearlyZero())
		{
			TurnBone(Out.Pose, ArmIndex[s], FQuat(Axis, FMath::DegreesToRadians(Turn)));
			TurnBone(Out.Pose, ElbowIndex[s], FQuat(Axis, FMath::DegreesToRadians(-0.6f * Turn))); // the forearm hangs down again
		}
	}
}

namespace RYAnim
{
	/** How far trunk and hips reach from their middle (cm; rest pose, by height): X to the sides, Y to the front, Z to the back. The plain body in the prisoner's clothes, and what fat, belly and bulk
	 *  of the look add. Measured on SK_Av_Body (w_fat, w_belly and w_bulk in Tools/Blender/avatar_kit_g161.py) */
	struct FGirth
	{
		double Height;
		FVector Plain, Fat, Belly, Bulk;
	};
	static const FGirth Girths[] =
	{
		{ 42.0, { 22.5, 9.0, 7.9 }, { 3.2, 3.5, 2.6 }, { 0.0, 0.0, 0.0 }, { 0.9, 1.0, 0.8 } },
		{ 50.0, { 22.2, 8.6, 7.7 }, { 3.2, 3.4, 2.5 }, { 0.0, 0.0, 0.0 }, { 0.9, 0.9, 0.7 } },
		{ 55.0, { 22.4, 12.2, 11.1 }, { 3.5, 4.0, 3.2 }, { 0.0, 0.2, 0.0 }, { 0.8, 1.0, 0.8 } },
		{ 62.0, { 23.1, 17.1, 16.8 }, { 5.2, 5.3, 3.3 }, { 0.0, 1.5, 0.0 }, { 0.5, 0.0, 0.6 } },
		{ 70.0, { 25.2, 22.1, 19.2 }, { 8.7, 8.9, 3.3 }, { 0.5, 6.9, 0.0 }, { 0.5, 0.2, 0.6 } },
		{ 78.0, { 26.7, 19.4, 19.0 }, { 8.8, 9.1, 1.9 }, { 0.1, 8.8, 0.0 }, { 0.9, 0.9, 0.6 } },
		{ 86.0, { 25.7, 20.0, 19.0 }, { 6.6, 7.6, 1.7 }, { 0.0, 6.0, 0.0 }, { 1.7, 2.4, 1.2 } },
		{ 94.0, { 22.8, 20.2, 20.2 }, { 3.9, 6.2, 1.6 }, { 0.3, 2.4, 0.0 }, { 2.4, 3.6, 2.4 } },
		{ 102.0, { 20.8, 17.1, 20.1 }, { 2.3, 3.2, 1.5 }, { 0.0, 0.3, 0.0 }, { 3.1, 3.3, 2.7 } },
		{ 110.0, { 20.1, 12.6, 17.9 }, { 1.5, 1.7, 1.9 }, { 0.0, 0.0, 0.0 }, { 2.6, 2.3, 3.3 } },
		{ 116.0, { 18.1, 9.8, 14.5 }, { 1.9, 2.2, 3.2 }, { 0.0, 0.0, 0.0 }, { 3.3, 2.7, 4.2 } },
		{ 123.0, { 16.0, 9.8, 14.0 }, { 0.0, 0.0, 0.0 }, { 0.0, 0.0, 0.0 }, { 0.0, 0.0, 0.0 } },
	};

	static void GirthAt(double Height, const FVector3f& Shape, FVector& Plain, FVector& Grown)
	{
		int32 I = 0;
		while (I < static_cast<int32>(UE_ARRAY_COUNT(Girths)) - 2 && Height > Girths[I + 1].Height)
		{
			++I;
		}
		const FGirth& A = Girths[I];
		const FGirth& B = Girths[I + 1];
		const double T = FMath::Clamp((Height - A.Height) / (B.Height - A.Height), 0.0, 1.0);
		Plain = FMath::Lerp(A.Plain, B.Plain, T);
		Grown = Plain + FMath::Lerp(A.Fat, B.Fat, T) * Shape.X + FMath::Lerp(A.Belly, B.Belly, T) * Shape.Y + FMath::Lerp(A.Bulk, B.Bulk, T) * Shape.Z;
	}

	/** From the middle to the skin, one way (X aside, Y ahead) */
	static double Reach(const FVector& Girth, const FVector2D& Way)
	{
		return 1.0 / FMath::Sqrt(FMath::Square(Way.X / Girth.X) + FMath::Square(Way.Y / (Way.Y > 0.0 ? Girth.Y : Girth.Z)));
	}
}

void FAnimNode_RYCharacter::KeepArmsOffBody(FPoseContext& Out) const
{
	const FVector3f Shape = Proxy->Inputs.BodyShape;
	if (Shape.X < 0.f || AimIndices.Num() == 0 || !PelvisIndex.IsValid() || !ThighIndex[0].IsValid() || !ThighIndex[1].IsValid())
	{
		return;
	}
	constexpr int32 Most = 7; // elbow, middle of the forearm, wrist, knuckles, tips of three fingers
	static constexpr double Free[Most] = { 5.0, 4.5, 3.5, 3.0, 1.5, 1.5, 1.5 };  // more room than that beside the trunk's skin is not kept
	static constexpr double Least[Most] = { 0.0, 2.0, 2.0, 1.0, 0.0, 0.0, 0.0 }; // with something in both hands never less than that
	static constexpr double Thick[Most] = { 4.5, 3.0, 0.5, 1.0, 0.0, 0.0, 0.0 }; // the least from the skin of a thigh
	FCompactPose& Pose = Out.Pose;

	// A machine, a crate or a swung tool is in both hands: they stay together
	const auto WeightOf = [this](ERYAnimOverlay Overlay) { return static_cast<double>(OverlayWeights[static_cast<int32>(Overlay)]); };
	const double Shot = FMath::Clamp(static_cast<double>(UpperSlotWeight), 0.0, 1.0);
	const double Machine = (1.0 - Shot) * FMath::Max3(WeightOf(ERYAnimOverlay::Carry), WeightOf(ERYAnimOverlay::VacuumHold), WeightOf(ERYAnimOverlay::SawHold));
	const double Held = FMath::Max(Machine, Shot * WeightOf(ERYAnimOverlay::ToolHold));
	const bool bTrunk = Held > 0.01 || FMath::Max3(Shape.X, Shape.Y, Shape.Z) > 0.03f;

	const FTransform ToRest = RYAnim::ComponentSpace(Pose, AimIndices[0]).Inverse() * SpineRest;
	const FTransform FromRest = ToRest.Inverse();
	const FVector Up = FromRest.TransformVectorNoScale(FVector::UpVector);
	const FVector2D Middle(SpineRest.GetLocation().X, SpineRest.GetLocation().Y + 0.7);
	FVector Thigh[2], Shank[2];
	for (int32 L = 0; L < 2; ++L)
	{
		Thigh[L] = RYAnim::ComponentSpace(Pose, ThighIndex[L]).GetLocation();
		Shank[L] = RYAnim::ComponentSpace(Pose, KneeIndex[L]).GetLocation() - Thigh[L];
	}

	struct FSide
	{
		FTransform Parent, Arm, Elbow, Hand;
		FVector S, E0, W0, E, W;             // shoulder; elbow and wrist of the clip, and now
		FVector To, Pole, Goal, Way, Step;
		FVector OfHand[Most];
		double Keep[Most] = {};
		double Upper = 0.0, Lower = 0.0, Near = 0.0;
		int32 Num = 3;
		FVector2D WristWay;
		FQuat Round = FQuat::Identity;       // a hand that lies on the belly goes on facing it on its way round

		double Longest() const { return (Upper + Lower) * 0.998; }
		FVector At(int32 K) const { return K == 0 ? E : K == 1 ? (E + W) * 0.5 : K == 2 ? W : W + Round.RotateVector(OfHand[K]); }
		void Solve(const FVector& Wrist, const FVector& Knee)
		{
			const FVector Line = (Wrist - S).GetSafeNormal(KINDA_SMALL_NUMBER, FVector::DownVector);
			const double Far = FMath::Clamp(FVector::Dist(Wrist, S), FMath::Abs(Upper - Lower) + 0.01, (Upper + Lower) * 0.999);
			const double Along = (Upper * Upper - Lower * Lower + Far * Far) / (2.0 * Far);
			E = S + Line * Along + FVector::VectorPlaneProject(Knee - S, Line).GetSafeNormal() * FMath::Sqrt(FMath::Max(0.0, Upper * Upper - Along * Along));
			W = S + Line * Far;
		}
	};
	FSide Sides[2];
	for (int32 H = 0; H < 2; ++H)
	{
		if (!HandIndex[H].IsValid() || !ElbowIndex[H].IsValid() || !ArmIndex[H].IsValid() || !PalmIndex[H][1].IsValid())
		{
			return;
		}
		FSide& A = Sides[H];
		A.Parent = RYAnim::ComponentSpace(Pose, Pose.GetParentBoneIndex(ArmIndex[H]));
		A.Arm = Pose[ArmIndex[H]] * A.Parent;
		A.Elbow = Pose[ElbowIndex[H]] * A.Arm;
		A.Hand = Pose[HandIndex[H]] * A.Elbow;
		A.S = A.Arm.GetLocation();
		A.E = A.E0 = A.Elbow.GetLocation();
		A.W = A.W0 = A.Hand.GetLocation();
		A.Upper = FVector::Dist(A.S, A.E0);
		A.Lower = FVector::Dist(A.E0, A.W0);
		A.OfHand[A.Num++] = (Pose[PalmIndex[H][1]] * A.Hand).GetLocation() - A.W0;
		for (int32 I = 0; I < TipIndices[H].Num() && A.Num < Most; ++I)
		{
			FCompactPoseBoneIndex Bone = TipIndices[H][I];
			FTransform Tip = Pose[Bone];
			for (Bone = Pose.GetParentBoneIndex(Bone); Bone.IsValid() && Bone != HandIndex[H]; Bone = Pose.GetParentBoneIndex(Bone))
			{
				Tip = Tip * Pose[Bone];
			}
			A.OfHand[A.Num++] = (Tip * A.Hand).GetLocation() - A.W0;
		}
	}
	const double Gap = FVector::Dist(Sides[0].W0, Sides[1].W0);
	const double Pair = FMath::Max(1.0 - FMath::Clamp((Gap - 28.0) / 8.0, 0.0, 1.0), Held * (1.0 - FMath::Clamp((Gap - 48.0) / 10.0, 0.0, 1.0)));

	const auto WayOf = [&Middle](const FVector& RestPoint) { return FVector2D(RestPoint.X - Middle.X, RestPoint.Y - Middle.Y); };
	const auto Together = [&Sides, Pair](const FVector& Left, const FVector& Right)
	{
		const FVector Common = Left.SizeSquared() > Right.SizeSquared() ? Left : Right;
		Sides[0].To += FMath::Lerp(Left, Common, Pair);
		Sides[1].To += FMath::Lerp(Right, Common, Pair);
	};
	// One arm is too short: the other hand waits for it
	const auto Within = [&Sides, &Together]()
	{
		for (int32 I = 0; I < 3; ++I)
		{
			FVector Back[2];
			for (int32 H = 0; H < 2; ++H)
			{
				const FVector Reach = Sides[H].To - Sides[H].S;
				Back[H] = Reach.GetSafeNormal() * -FMath::Max(0.0, Reach.Size() - Sides[H].Longest());
			}
			if (Back[0].IsNearlyZero() && Back[1].IsNearlyZero())
			{
				return;
			}
			Together(Back[0], Back[1]);
		}
	};

	// How free every point is of the plain body: so free it stays
	for (FSide& A : Sides)
	{
		A.WristWay = WayOf(ToRest.TransformPosition(A.W0));
		for (int32 K = 0; bTrunk && K < A.Num; ++K)
		{
			const FVector P = ToRest.TransformPosition(A.At(K));
			const FVector2D Off = WayOf(P);
			FVector Plain, Grown;
			RYAnim::GirthAt(P.Z, Shape, Plain, Grown);
			const double Room = Off.Size() - (Off.Size() > 0.1 ? RYAnim::Reach(Plain, Off.GetSafeNormal()) : 0.0);
			A.Keep[K] = FMath::Min(Free[K], Room);
			A.Keep[K] += FMath::Max(0.0, Least[K] - A.Keep[K]) * Held;
			A.Near = K == 2 ? (1.0 - FMath::Clamp((Room - 4.0) / 6.0, 0.0, 1.0)) * (1.0 - Pair) : A.Near;
		}
	}
	// Crouching, the thighs come up to where a machine is held: it is held higher
	const double Lift = Machine * (1.0 - FMath::Clamp((RYAnim::ComponentSpace(Pose, PelvisIndex).GetLocation().Z - 46.0) / 16.0, 0.0, 1.0));
	bool bMoved = Lift > 0.01;
	if (bMoved)
	{
		for (FSide& A : Sides)
		{
			A.Solve(A.W0 + FVector(0.0, 7.0, 15.0) * Lift, A.E0 + FVector(0.0, 3.5, 7.5) * Lift);
		}
	}
	for (int32 Pass = 0; Pass < 9; ++Pass)
	{
		double Largest = 0.0;
		for (FSide& A : Sides)
		{
			FVector Need[Most], OfTheHand = FVector::ZeroVector;
			for (int32 K = 0; K < A.Num; ++K)
			{
				Need[K] = FVector::ZeroVector;
				const FVector At = A.At(K);
				if (bTrunk)
				{
					const FVector P = ToRest.TransformPosition(At);
					const FVector2D Off = WayOf(P), Way = Off.GetSafeNormal();
					FVector Plain, Grown;
					RYAnim::GirthAt(P.Z, Shape, Plain, Grown);
					if (const double Lacks = Way.IsZero() ? 0.0 : RYAnim::Reach(Grown, Way) + A.Keep[K] - Off.Size(); Lacks > 0.0)
					{
						Need[K] = FromRest.TransformVectorNoScale(FVector(Way * Lacks, 0.0));
					}
				}
				for (int32 L = 0; L < 2; ++L)
				{
					const double T = FMath::Clamp(((At - Thigh[L]) | Shank[L]) / FMath::Max(1.0, Shank[L].SizeSquared()), 0.0, 1.0);
					const FVector Beside = At - Thigh[L] - Shank[L] * T;
					const double Dist = Beside.Size(), Skin = FMath::Lerp(9.7, 8.2, T) + Shape.X * FMath::Lerp(3.5, 2.5, T) + Thick[K];
					if (Dist < Skin && Dist > 0.01)
					{
						Need[K] += Beside * ((Skin - Dist) / Dist);
					}
				}
				Largest = FMath::Max(Largest, Need[K].Size());
				if (K >= 2 && Need[K].SizeSquared() > OfTheHand.SizeSquared())
				{
					OfTheHand = Need[K];
				}
			}
			A.Step = OfTheHand + Need[1] * 0.5;
			A.Goal = A.E + Need[0];
			A.Pole = A.Goal + Need[1];
			A.Way = Need[0].GetSafeNormal();
			A.To = A.W;
		}
		if (Largest < 0.1)
		{
			break; // at once for nearly everybody
		}
		bMoved = true;
		Together(Sides[0].Step, Sides[1].Step);
		for (int32 H = 0; H < 2; ++H)
		{
			// Too far in front of a big belly: round to its side
			FSide& A = Sides[H];
			A.To += FromRest.TransformVectorNoScale(FVector(H == 0 ? 2.0 : -2.0, 0.0, 0.0)) * (FMath::Max(0.0, FVector::Dist(A.To, A.S) - A.Longest()) * (1.0 - Pair));
		}
		Within();
		for (FSide& A : Sides)
		{
			// The elbow cannot get away while the wrist stays: the wrist goes along
			A.Solve(A.To, A.Pole);
			A.Step = A.Way * FMath::Max(0.0, (A.Goal - A.E) | A.Way);
			A.To = A.W;
		}
		Together(Sides[0].Step, Sides[1].Step);
		Within();
		for (FSide& A : Sides)
		{
			A.Solve(A.To, A.E + A.Step);
			const FVector2D Now = WayOf(ToRest.TransformPosition(A.W));
			A.Round = FQuat(Up, A.Near * FMath::Atan2(FVector2D::CrossProduct(A.WristWay, Now), FVector2D::DotProduct(A.WristWay, Now)));
		}
	}
	if (!bMoved)
	{
		return;
	}
	for (int32 H = 0; H < 2; ++H)
	{
		// The bones go the shortest way, a free hand takes half of the forearm's turn
		const FSide& A = Sides[H];
		const FQuat Fore = FQuat::FindBetweenVectors(A.W0 - A.E0, A.W - A.E);
		const FQuat ArmTurn = FQuat::FindBetweenVectors(A.E0 - A.S, A.E - A.S) * A.Arm.GetRotation(), ElbowTurn = Fore * A.Elbow.GetRotation();
		const FQuat HandTurn = A.Round * FQuat::Slerp(FQuat::Identity, Fore, 0.5 * (1.0 - Pair)) * A.Hand.GetRotation();
		Pose[ArmIndex[H]].SetRotation((A.Parent.GetRotation().Inverse() * ArmTurn).GetNormalized());
		Pose[ElbowIndex[H]].SetRotation((ArmTurn.Inverse() * ElbowTurn).GetNormalized());
		Pose[HandIndex[H]].SetRotation((ElbowTurn.Inverse() * HandTurn).GetNormalized());
	}
}

void FAnimNode_RYCharacter::Evaluate_AnyThread(FPoseContext& Output)
{
	if (Layers.Num() == 0)
	{
		Output.ResetToRefPose();
		return;
	}

	EvaluateLayer(Layers[0], Output);
	float Acc = Layers[0].Weight;
	if (Layers.Num() > 1)
	{
		FPoseContext LayerPose(Output);
		for (int32 I = 1; I < Layers.Num(); ++I)
		{
			if (Layers[I].Weight > 0.001f)
			{
				EvaluateLayer(Layers[I], LayerPose);
				RYAnim::AddWeighted(Output, Acc, LayerPose, Layers[I].Weight);
			}
		}
	}

	FPushHands PushHands;
	ApplyPushBody(Output, PushHands);
	ApplyOverlays(Output); // before the hips turn: the saw's clips bring a spine of their own, which has to take the turn back
	ApplyHipYaw(Output);
	ApplyUpperBodySlot(Output);
	ApplyArmSpread(Output); // before everything that puts a hand somewhere
	ApplyAim(Output);
	ApplyHeadYaw(Output);
	ApplyLean(Output);
	Output.Pose.NormalizeRotations();
	ApplyFootIK(Output);
	KeepArmsOffBody(Output); // the last of what the clips do; from here on the hands go to real things
	ApplyHold(Output);
	ApplyToolPlace(Output);
	ApplyPushHands(Output, PushHands);
	ApplySeatHold(Output);
	ApplyArmsOut(Output);
	ApplyPlay(Output);
	ApplySmokeDraw(Output);
	KeepHandsAboveGround(Output);
}

// ---------------------------------------------------------------------------------------------------------------------
// Instance

URYCharacterAnimInstance::URYCharacterAnimInstance()
{
	OverlayAnims.SetNum(RYAnim::NumOverlays);
	OverlayRootBones.SetNum(RYAnim::NumOverlays);
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::ToolHold)] = TEXT("-RightHand");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::Flashlight)] = TEXT("RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::Carry)] = TEXT("LeftShoulder,RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::VacuumHold)] = TEXT("LeftShoulder,RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::VacuumSuck)] = TEXT("LeftShoulder,RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SawHold)] = TEXT("Spine1"); // the back leans with the saw's weight
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SawCut)] = TEXT("Spine");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::DrinkHold)] = TEXT("RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SmokeHold)] = TEXT("RightShoulder"); // G-126
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SmokeDraw)] = TEXT("RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::WeightHold)] = TEXT("RightShoulder");
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SmokeArm)] = TEXT("RightShoulder"); // G-142
	OverlayRootBones[static_cast<int32>(ERYAnimOverlay::SmokeTable)] = TEXT("-RightHand");
	UpperBodyRootBones = { TEXT("Spine") };
	SpineBones = { TEXT("Spine"), TEXT("Spine1"), TEXT("Spine2") };
	FootIKBones = { TEXT("LeftFoot"), TEXT("RightFoot") };
	AimBones = { TEXT("Spine"), TEXT("Spine1"), TEXT("Spine2"), TEXT("Neck"), TEXT("Head") };
}

FAnimInstanceProxy* URYCharacterAnimInstance::CreateAnimInstanceProxy()
{
	return new FRYCharacterAnimProxy(this);
}

void URYCharacterAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete static_cast<FRYCharacterAnimProxy*>(InProxy);
}

void URYCharacterAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();

	FRYCharacterAnimProxy& Proxy = GetProxyOnGameThread<FRYCharacterAnimProxy>();
	RYAnim::FConfig& Config = Proxy.Config;
	Config = RYAnim::FConfig();
	MeasuredStrides.Reset();

	if (Locomotion)
	{
		Config.Idle = Locomotion->Idle;
		for (const FRYLocomotionSample& Sample : Locomotion->Moving)
		{
			if (!Sample.Anim)
			{
				continue;
			}
			const FRYClipStride Stride = URYLocomotionBlendSet::MeasureStride(Sample.Anim, Locomotion->LeftFootBone, Locomotion->RightFootBone);
			MeasuredStrides.Add(Stride);

			RYAnim::FMoveSample Move;
			Move.Anim = Sample.Anim;
			Move.AnimLength = FMath::Max(0.05f, Sample.Anim->GetPlayLength());
			Move.Length = Move.AnimLength;
			Move.Speed = Sample.Speed > 0.f ? Sample.Speed : (Stride.bValid ? Stride.Speed : 150.f * (Config.Moving.Num() + 1));
			Move.LeftPlant = Stride.bValid ? Stride.LeftPlantPhase : 0.f;
			if (Config.Moving.Num() == 0 && Stride.bValid)
			{
				float Rel = Stride.RightPlantPhase - Stride.LeftPlantPhase;
				Config.RightPlantRel = Rel - FMath::FloorToFloat(Rel);
			}
			Config.Moving.Add(Move);
			// A faster copy of the same clip: between the two the clip just speeds up, stride unchanged
			if (Sample.MaxPlayRate > 1.01f)
			{
				RYAnim::FMoveSample Fast = Move;
				Fast.Speed = Move.Speed * Sample.MaxPlayRate;
				Fast.Length = Move.Length / Sample.MaxPlayRate;
				Config.Moving.Add(Fast);
			}
		}
		Config.Moving.Sort([](const RYAnim::FMoveSample& A, const RYAnim::FMoveSample& B) { return A.Speed < B.Speed; });
	}

	auto SetClip = [&](ERYAnimState State, const FRYClip& Clip) { Config.States[static_cast<int32>(State)] = Clip; };
	SetClip(ERYAnimState::JumpStart, JumpStart);
	SetClip(ERYAnimState::InAir, InAir);
	SetClip(ERYAnimState::Land, Land);
	SetClip(ERYAnimState::KnockFall, KnockFall);
	SetClip(ERYAnimState::KnockLying, KnockLying);
	SetClip(ERYAnimState::KnockGetUp, KnockGetUp);
	SetClip(ERYAnimState::HandsUp, HandsUp);
	SetClip(ERYAnimState::Trip, Trip);
	SetClip(ERYAnimState::StandUp, StandUp);
	SetClip(ERYAnimState::Swim, Swim);
	SetClip(ERYAnimState::SitRocket, SitRocket);
	SetClip(ERYAnimState::SitBoat, SitBoat);
	SetClip(ERYAnimState::SitStool, SitStool);
	SetClip(ERYAnimState::SitToilet, SitToilet);
	SetClip(ERYAnimState::LieBed, LieBed);
	SetClip(ERYAnimState::SitCards, SitCards);
	SetClip(ERYAnimState::SitSofa, SitSofa);
	SetClip(ERYAnimState::SitBar, SitBar);
	SetClip(ERYAnimState::SitDrive, SitDrive);
	SetClip(ERYAnimState::SitRideFront, SitRideFront);
	SetClip(ERYAnimState::SitRideBack, SitRideBack);
	SetClip(ERYAnimState::SitOkey, SitOkey);
	SetClip(ERYAnimState::GymPullUp, GymPullUp);
	SetClip(ERYAnimState::GymDips, GymDips);
	SetClip(ERYAnimState::GymBench, GymBench);
	if (const USkeletalMesh* Body = SitDrive.Anim ? GetSkelMeshComponent()->GetSkeletalMeshAsset() : nullptr)
	{
		Config.bFist = FRYHandRig::BodyGrip(Body, Config.Fist[0], FRYHandRig::Left) && FRYHandRig::BodyGrip(Body, Config.Fist[1], FRYHandRig::Right);
		if (Config.bFist)
		{
			Config.HandRig.Init(Body->GetRefSkeleton());
		}
		// The clip's hand lies on Koca's knee; Zargana's and the shared body's are thinner
		Config.KneeDrop = Body->GetFName() == TEXT("SK_Zargana") || Body->GetFName() == TEXT("SK_Av_Body") ? 5.f : 0.f;
	}
	SetClip(ERYAnimState::Push, PushBrace);
	Config.Acts = Acts;
	for (int32 O = 0; O < RYAnim::NumOverlays && O < OverlayAnims.Num(); ++O)
	{
		Config.Overlays[O] = OverlayAnims[O];
	}
	Config.OverlayRoots = OverlayRootBones;
	Config.UpperRoots = UpperBodyRootBones;
	Config.Pelvis = PelvisBone;
	Config.Spine = SpineBones;
	Config.StateBlend = StateBlendTime;
	Config.MaxHipYaw = MaxHipYaw;
	Config.FallDelay = FallDelay;
	Config.LandAfter = LandAfterAirTime;
	Config.bFootIK = bFootIK && FootIKBones.Num() >= 2;
	Config.Feet[0] = FootIKBones.IsValidIndex(0) ? FootIKBones[0] : NAME_None;
	Config.Feet[1] = FootIKBones.IsValidIndex(1) ? FootIKBones[1] : NAME_None;
	Config.Hands[0] = GroundedHandBones.IsValidIndex(0) ? GroundedHandBones[0] : NAME_None;
	Config.Hands[1] = GroundedHandBones.IsValidIndex(1) ? GroundedHandBones[1] : NAME_None;
	Config.PushHands[0] = PushHandBones.IsValidIndex(0) ? PushHandBones[0] : NAME_None;
	Config.PushHands[1] = PushHandBones.IsValidIndex(1) ? PushHandBones[1] : NAME_None;
	Config.PushReference = PushReference;
	if (PushWalk)
	{
		const FRYClipStride Stride = URYLocomotionBlendSet::MeasureStride(PushWalk, Config.Feet[0], Config.Feet[1]);
		RYAnim::FMoveSample& Move = Config.PushMove;
		Move.Anim = PushWalk;
		Move.AnimLength = FMath::Max(0.05f, PushWalk->GetPlayLength());
		Move.Length = Move.AnimLength;
		Move.Speed = Stride.bValid ? Stride.Speed : 110.f;
		Move.LeftPlant = Stride.bValid ? Stride.LeftPlantPhase : 0.f;
		if (Stride.bValid)
		{
			const float Rel = Stride.RightPlantPhase - Stride.LeftPlantPhase;
			Config.PushRightPlantRel = Rel - FMath::FloorToFloat(Rel);
		}
		Config.bPushMove = true;
		UE_LOG(LogTemp, Log, TEXT("RYAnim push walk: %.0f cm/s (stride %s)"), Move.Speed, Stride.bValid ? TEXT("measured") : TEXT("fallback"));
	}
	Config.FootMaxOffset = FootIKMaxOffset;
	Config.FootMaxTilt = FootIKMaxTilt;
	Config.AimBones = AimBones;
	Config.MaxAimPitch = MaxAimPitch;

	Config.CrouchIdle = CrouchIdle;
	if (CrouchWalk)
	{
		const FName LeftFoot = Locomotion ? Locomotion->LeftFootBone : FName(TEXT("LeftFoot"));
		const FName RightFoot = Locomotion ? Locomotion->RightFootBone : FName(TEXT("RightFoot"));
		const FRYClipStride Stride = URYLocomotionBlendSet::MeasureStride(CrouchWalk, LeftFoot, RightFoot);
		RYAnim::FMoveSample& Move = Config.CrouchMove;
		Move.Anim = CrouchWalk;
		Move.AnimLength = FMath::Max(0.05f, CrouchWalk->GetPlayLength());
		Move.Length = Move.AnimLength;
		Move.Speed = CrouchWalkSpeed > 0.f ? CrouchWalkSpeed : (Stride.bValid ? Stride.Speed : 120.f);
		Move.LeftPlant = Stride.bValid ? Stride.LeftPlantPhase : 0.f;
		if (Stride.bValid)
		{
			const float Rel = Stride.RightPlantPhase - Stride.LeftPlantPhase;
			Config.CrouchRightPlantRel = Rel - FMath::FloorToFloat(Rel);
		}
		Config.bCrouchMove = true;
		UE_LOG(LogTemp, Log, TEXT("RYAnim crouch walk %s: %.0f cm/s (stride %s)"), *CrouchWalk->GetName(), Move.Speed, Stride.bValid ? TEXT("measured") : TEXT("fallback"));
	}
}

void URYCharacterAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);

	// The previous worker update is finished here, so its outputs can be drained
	FRYCharacterAnimProxy& Proxy = GetProxyOnGameThread<FRYCharacterAnimProxy>();
	for (const bool bLeft : Proxy.PendingPlants)
	{
		++FootPlantCount;
		OnFootPlant.Broadcast(bLeft);
	}
	Proxy.PendingPlants.Reset();
	for (const ERYAnimState State : Proxy.EnteredStates)
	{
		StateHistory.Add(RYAnim::StateName(State));
		if (State == ERYAnimState::KnockFall || State == ERYAnimState::Trip)
		{
			UCOMP_Avatar::LaughAt(GetOwningActor());
		}
	}
	Proxy.EnteredStates.Reset();
	if (StateHistory.Num() > 64)
	{
		StateHistory.RemoveAt(0, StateHistory.Num() - 64);
	}
	DebugState = Proxy.State;
	DebugText = Proxy.Debug;

	FRYAnimInputs Inputs;
	GatherInputs(Inputs);
	if (!Avatar.IsValid() && GetSkelMeshComponent() && GetSkelMeshComponent()->GetSkeletalMeshAsset() == UCOMP_Avatar::BodyMesh())
	{
		Avatar = UCOMP_Avatar::Of(GetSkelMeshComponent()); // may come later than this graph
	}
	Inputs.ArmSpread = Avatar.IsValid() ? Avatar->GetArmSpread() : 0.f;
	if (Avatar.IsValid())
	{
		Inputs.BodyShape = Avatar->GetBodyShape();
	}
	Inputs.BodyYaw = GetSkelMeshComponent() ? GetSkelMeshComponent()->GetComponentRotation().Yaw : 0.f;
	ShowOnFace(Inputs, DeltaSeconds);
	TraceFeet(Inputs);
	if (const APawn* Pawn = TryGetPawnOwner())
	{
		Inputs.AimAxis = GetSkelMeshComponent()->GetComponentTransform().InverseTransformVectorNoScale(Pawn->GetActorRightVector());
	}
	Proxy.Inputs = Inputs;
}

void URYCharacterAnimInstance::ShowOnFace(const FRYAnimInputs& Inputs, float DeltaSeconds)
{
	if (!Avatar.IsValid())
	{
		return;
	}
	FallingFor = DebugState == ERYAnimState::InAir ? FallingFor + DeltaSeconds : 0.f;
	ERYAvatarMood Mood = Inputs.Mood;
	float By = 1.f;
	auto Is = [&Mood, &By](ERYAvatarMood What, float HowMuch) { Mood = What; By = HowMuch; };
	switch (DebugState)
	{
	case ERYAnimState::KnockFall:
	case ERYAnimState::Trip:      Is(ERYAvatarMood::Shock, 1.f); break;
	case ERYAnimState::KnockLying: Is(ERYAvatarMood::Dizzy, 1.f); break;
	case ERYAnimState::KnockGetUp:
	case ERYAnimState::StandUp:   Is(ERYAvatarMood::Dizzy, .5f); break;
	case ERYAnimState::HandsUp:   Is(ERYAvatarMood::Shock, .55f); break;
	case ERYAnimState::InAir:     Is(ERYAvatarMood::Shock, FMath::Clamp((FallingFor - .3f) * 2.f, 0.f, 1.f)); break;
	case ERYAnimState::Swim:      Is(ERYAvatarMood::Strain, .4f); break;
	case ERYAnimState::LieBed:    Is(ERYAvatarMood::Sleep, 1.f); break;
	case ERYAnimState::SitToilet: Is(ERYAvatarMood::Strain, .7f); break;
	case ERYAnimState::SitStool:  Is(ERYAvatarMood::Strain, .6f); break;
	case ERYAnimState::GymPullUp:
	case ERYAnimState::GymDips:
	case ERYAnimState::GymBench:  Is(ERYAvatarMood::Strain, .3f + .7f * FMath::Clamp(Inputs.SeatScrub, 0.f, 1.f)); break;
	case ERYAnimState::Push:      Is(ERYAvatarMood::Strain, .25f + .75f * Inputs.PushEffort); break;
	default:
		if (Mood != ERYAvatarMood::Calm)
		{
			break;
		}
		const bool bOneShot = GetCurrentActiveMontage() != nullptr;
		switch (Inputs.Overlay)
		{
		case ERYAnimOverlay::SmokeDraw: Is(ERYAvatarMood::Puff, 1.f); break;
		case ERYAnimOverlay::DrinkHold: Is(bOneShot ? ERYAvatarMood::Puff : ERYAvatarMood::Smile, bOneShot ? 1.f : .35f); break;
		case ERYAnimOverlay::SawCut:    Is(ERYAvatarMood::Strain, .45f); break;
		case ERYAnimOverlay::ToolHold:  Is(bOneShot ? ERYAvatarMood::Strain : ERYAvatarMood::Calm, .55f); break;
		default: break;
		}
	}
	Avatar->SetBodyMood(Mood, By);
}

void URYCharacterAnimInstance::TraceFeet(FRYAnimInputs& Inputs) const
{
	Inputs.bFootGroundValid = false;
	const ACharacter* Character = Cast<ACharacter>(TryGetPawnOwner());
	const USkeletalMeshComponent* Mesh = GetSkelMeshComponent();
	UWorld* World = GetWorld();
	if (!bFootIK || !Character || !Mesh || !World || FootIKBones.Num() < 2 || Inputs.bInAir || Inputs.bArmsOut || !Character->GetCapsuleComponent())
	{
		return;
	}
	const float Bottom = Character->GetActorLocation().Z - Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RYFootIK), false, Character);
	const FTransform& ToComponent = Mesh->GetComponentTransform();
	int32 Found = 0;
	for (int32 F = 0; F < 2; ++F)
	{
		Inputs.FootGround[F] = 0.f;
		Inputs.FootNormal[F] = FVector::UpVector;
		const FVector Foot = Mesh->GetSocketLocation(FootIKBones[F]);
		const FVector Start(Foot.X, Foot.Y, Bottom + FootIKMaxOffset + 5.f);
		const FVector End(Foot.X, Foot.Y, Bottom - FootIKMaxOffset - 5.f);
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) && Hit.ImpactNormal.Z > 0.6f)
		{
			Inputs.FootGround[F] = Hit.ImpactPoint.Z - Bottom;
			Inputs.FootNormal[F] = ToComponent.InverseTransformVectorNoScale(Hit.ImpactNormal);
			++Found;
		}
	}
	Inputs.bFootGroundValid = Found == 2;
}

void URYCharacterAnimInstance::NativePostEvaluateAnimation()
{
	Super::NativePostEvaluateAnimation();
	const FRYCharacterAnimProxy& Proxy = GetProxyOnGameThread<FRYCharacterAnimProxy>();
	CarryPalms = Proxy.Palms;
	bCarryPalms = Proxy.bPalms;
}

UAnimMontage* URYCharacterAnimInstance::PlayUpperBody(UAnimSequenceBase* Anim, float BlendIn, float BlendOut, float PlayRate)
{
	if (!Anim)
	{
		return nullptr;
	}
	return PlaySlotAnimationAsDynamicMontage(Anim, UpperBodySlotName, BlendIn, BlendOut, PlayRate);
}
