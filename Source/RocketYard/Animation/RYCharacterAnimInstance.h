// Rocket Yard — native animation graph shared by prisoners and guards.
//
// The graph is built in C++ instead of an Animation Blueprint so it can be reviewed and merged as text:
//   FullBody slot ("DefaultSlot")
//     └ character node: state machine (locomotion, jump start, in air, land, knockdown, hands up, acts)
//          · locomotion: idle/walk/run blend with stride-matched play rates (no foot sliding)
//          · direction warp: hips turn toward the move direction, upper body keeps facing forward
//          · arm overlays: tool grip, flashlight, carry (layered per bone)
//          · upper-body slot ("UpperBody") for one-shot montages over the running legs

#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Core/RYAvatarTypes.h"
#include "Engine/DataAsset.h"
#include "Player/RYHandRig.h"
#include "RYCharacterAnimInstance.generated.h"

class UAnimSequence;
class UAnimSequenceBase;
class UAnimMontage;
struct FRYCharacterAnimProxy;

/** One moving sample of the locomotion blend (walk, run, ...). */
USTRUCT(BlueprintType)
struct FRYLocomotionSample
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	TObjectPtr<UAnimSequence> Anim;

	/** Ground speed (cm/s) at which the planted foot does not slide at play rate 1. 0 = measured from the clip at spawn. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	float Speed = 0.f;

	/** The clip may play up to this much faster (stride kept) before the next sample takes over, e.g. a slow walk used for a brisk one. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion", meta = (ClampMin = "1.0", ClampMax = "2.0"))
	float MaxPlayRate = 1.f;
};

/** Step data measured from a looping locomotion clip. */
USTRUCT(BlueprintType)
struct FRYClipStride
{
	GENERATED_BODY()

	/** Planted-foot speed in cm/s at play rate 1. */
	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	float Speed = 0.f;

	/** Normalized time at which the left foot touches down. */
	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	float LeftPlantPhase = 0.f;

	/** Normalized time at which the right foot touches down. */
	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	float RightPlantPhase = 0.5f;

	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	bool bValid = false;
};

/** Locomotion blend description: idle plus moving samples ordered by speed (the project's "blend space"). */
UCLASS(BlueprintType)
class ROCKETYARD_API URYLocomotionBlendSet : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	TObjectPtr<UAnimSequence> Idle;

	/** Moving samples, slowest first. Between two samples the blend weight is solved so the planted foot moves exactly at ground speed; above the last sample its play rate rises. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	TArray<FRYLocomotionSample> Moving;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	FName LeftFootBone = TEXT("LeftFoot");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Locomotion")
	FName RightFootBone = TEXT("RightFoot");

	/** Measures planted-foot speed and the touch-down phases of a looping clip (component space, so mesh import scale is included). */
	UFUNCTION(BlueprintCallable, Category = "Locomotion")
	static FRYClipStride MeasureStride(UAnimSequence* Anim, FName LeftFoot, FName RightFoot);
};

/** A clip or a time range of one, played by a state. */
USTRUCT(BlueprintType)
struct FRYClip
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	TObjectPtr<UAnimSequence> Anim;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	float StartTime = 0.f;

	/** Negative = end of the clip. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	float EndTime = -1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	float PlayRate = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	bool bLoop = false;

	/** Loop back and forth instead of wrapping (for a held range such as the top of a jump). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Clip")
	bool bPingPong = false;

	float GetStart() const;
	float GetEnd() const;
	/** Seconds the range takes at its play rate. */
	float GetDuration() const;
	/** Clip time for a state that has been active for StateTime seconds. */
	float TimeAt(float StateTime) const;
};

UENUM(BlueprintType)
enum class ERYAnimState : uint8
{
	Locomotion,
	JumpStart,
	InAir,
	Land,
	KnockFall,
	KnockLying,
	KnockGetUp,
	HandsUp,
	Act,
	Trip,
	StandUp,
	/** F4-07: in the water */
	Swim,
	/** F5-05: sitting in a rocket seat / on a boat bench */
	SitRocket,
	SitBoat,
	/** G-32: leaning over the arm wrestling table */
	SitStool,
	/** G-47: on a toilet chair, on the back in bed */
	SitToilet,
	LieBed,
	/** G-08: at the card table */
	SitCards,
	/** G-100: on a sofa, on a bar stool */
	SitSofa,
	SitBar,
	/** G-102: in the tuktuk: at the wheel, beside the driver, behind */
	SitDrive,
	SitRideFront,
	SitRideBack,
	/** G-109: at the okey table */
	SitOkey,
	/** G-124: the exercise says how far the clip is, not the clock (FRYAnimInputs::SeatScrub) */
	GymPullUp,
	GymDips,
	GymBench,
	/** G-73: leaning on the mine cart, both hands on its edge */
	Push,
	Count UMETA(Hidden)
};

UENUM(BlueprintType)
enum class ERYAnimOverlay : uint8
{
	None,
	ToolHold,
	Flashlight,
	Carry,
	/** G-83: the soil vacuum at the hip; Suck lies over Hold while its motor runs */
	VacuumHold,
	VacuumSuck,
	/** G-84: the chainsaw; Cut lies over Hold while it runs */
	SawHold,
	SawCut,
	/** G-100: a glass upright in front of him; the sip is a one-shot clip */
	DrinkHold,
	/** G-126: a cigarette beside the hip; Draw, at the mouth, lies over Hold */
	SmokeHold,
	/** G-142, instead of Hold at a game table: the arm on the table (at the card table it would be in the lap), and only the fingers over it */
	SmokeArm,
	SmokeTable,
	SmokeDraw,
	/** G-124: a dumbbell beside the thigh */
	WeightHold,
	Count UMETA(Hidden)
};

/** What the character tells the graph each frame (game thread). */
struct FRYAnimInputs
{
	FVector LocalVelocity = FVector::ZeroVector; // actor space
	/** G-280: where the body looks in the world, in degrees; standing feet stay behind when it turns */
	float BodyYaw = 0.f;
	bool bInAir = false;
	/** F4-07: swimming */
	bool bSwimming = false;
	/** F3-09: crouching (prisoners); the locomotion layer crossfades to the crouch idle/walk */
	bool bCrouched = false;
	bool bKnockedDown = false;
	bool bGettingUp = false;
	bool bHandsUp = false;
	/** F5-05: 0 standing, 1 rocket seat, 2 boat bench */
	uint8 SeatPose = 0;
	int32 ActIndex = INDEX_NONE;
	/** Guards: 0 none, 1 tripped and lying, 2 standing up. */
	uint8 DownPhase = 0;
	ERYAnimOverlay Overlay = ERYAnimOverlay::None;
	/** G-73: pushes something heavy. All in the mesh component's space: the edge under the left and the right palm, the way he pushes */
	bool bPushing = false;
	FVector PushRim[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector PushInto = FVector::ForwardVector;
	/** 0 = light, 1 = he can hardly move it */
	float PushEffort = 0.f;
	/** Aim pitch in degrees (+ up), used by the aim offset. */
	float AimPitch = 0.f;

	/** G-337: his face is turned this far from his body (degrees, + to his right) */
	float HeadYaw = 0.f;
	/** Foot IK (F3-05): ground height under each foot relative to the capsule's bottom (cm, + higher), left then right */
	float FootGround[2] = { 0.f, 0.f };
	/** Ground normal under each foot, in the mesh component's space */
	FVector FootNormal[2] = { FVector::UpVector, FVector::UpVector };
	/** False when the traces found nothing to stand on (IK fades out) */
	bool bFootGroundValid = false;
	/** The character's sideways axis in the mesh component's space: aim pitch turns the spine about it (F3-07) */
	FVector AimAxis = FVector::ForwardVector;
	/** G-61: both hands lie against a carried thing (the mesh component's space, left then right): where the palm touches, where palm and fingers look */
	bool bHold = false;
	FVector HoldAt[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector HoldPalm[2] = { FVector::UpVector, FVector::UpVector };
	FVector HoldFingers[2] = { FVector::ForwardVector, FVector::ForwardVector };
	/** G-84: the tool in the right hand has its own place in the world (a saw in its cut) and both arms go with it: where the tool is
	 *  (the mesh component's space), and how it sits in the hand (the right hand bone's space) */
	bool bToolPlaced = false;
	FTransform ToolPlace = FTransform::Identity;
	FTransform ToolInHand = FTransform::Identity;
	/** G-206: only the right arm goes with it, also while he is at an act */
	bool bToolOneHand = false;
	/** G-102: what each hand keeps hold of in his seat (FRYSeatGrips, but in the mesh component's space) */
	bool bGrip[2] = { false, false };
	FVector GripAt[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector GripThumb[2] = { FVector::UpVector, FVector::UpVector };
	float GripSlide = 0.f;
	/** G-365: on a bar stool, the right hand pulls the lever at Grip..[1] */
	bool bPulls = false;
	/** The steering wheel, -1 .. 1: his shoulders go along */
	float Steer = 0.f;
	/** G-124: how far the repetition is, 0 .. 1 */
	float SeatScrub = 0.f;
	/** G-161: degrees the upper arms stay away from a big body at least */
	float ArmSpread = 0.f;
	/** G-361: both arms out for the balance, where they point (the mesh component's space, left then right) */
	bool bArmsOut = false;
	FVector ArmWay[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector ForearmWay[2] = { FVector::ZeroVector, FVector::ZeroVector };
	/** G-353: both hands play something: where they are (the mesh component's space, left then right) */
	bool bPlays = false;
	FRYHandAt PlayAt[2];
	/** G-167: fat, belly and bulk of the look (0 .. 1 each); X below 0: not the shared body */
	FVector3f BodyShape = FVector3f(-1.f, 0.f, 0.f);
	/** G-167: what is on his mind, when his body says nothing else (a guard who hunts somebody) */
	ERYAvatarMood Mood = ERYAvatarMood::Calm;
};

DECLARE_MULTICAST_DELEGATE_OneParam(FRYOnFootPlant, bool /*bLeftFoot*/);

/** Shared native animation graph. Subclasses fill the clips and GatherInputs. */
UCLASS(Abstract, Transient, NotBlueprintable)
class ROCKETYARD_API URYCharacterAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	URYCharacterAnimInstance();

	static const FName UpperBodySlotName;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<URYLocomotionBlendSet> Locomotion;

	/** F3-09: crouch locomotion (idle and one walk cycle); empty = no crouch pose */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation|Crouch")
	TObjectPtr<UAnimSequence> CrouchIdle;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation|Crouch")
	TObjectPtr<UAnimSequence> CrouchWalk;

	/** Ground speed of the crouch walk at play rate 1; 0 = measured from the clip */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Animation|Crouch")
	float CrouchWalkSpeed = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip JumpStart;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip InAir;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip Land;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip KnockFall;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip KnockLying;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip KnockGetUp;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip HandsUp;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip Trip;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip StandUp;

	/** F4-07: looped while swimming */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip Swim;

	/** F5-05: looped while seated */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitRocket;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitBoat;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitStool;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitToilet;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip LieBed;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitCards;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitSofa;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitBar;

	/** G-102 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitDrive;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitRideFront;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitRideBack;

	/** G-109 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip SitOkey;

	/** G-124 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip GymPullUp;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip GymDips;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FRYClip GymBench;

	/** G-73: one cycle of driving steps, and braced against something that does not move. Made for hands on PushReference; empty = no push pose */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|Push")
	TObjectPtr<UAnimSequence> PushWalk;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|Push")
	FRYClip PushBrace;

	/** Where the clips have the edge: in front of the body, to each side of it, above the floor (cm) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|Push")
	FVector PushReference = FVector(53.0, 21.0, 112.0);

	/** Standing activities picked by FRYAnimInputs::ActIndex (guard watch, point, search, inspect). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FRYClip> Acts;

	/** Per-bone overlays, indexed by ERYAnimOverlay. Each is sampled looping and laid over the bones below OverlayRootBones. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<TObjectPtr<UAnimSequence>> OverlayAnims;

	/** Bones whose subtrees each overlay replaces; a leading '-' keeps the named bone itself and only takes its children. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FString> OverlayRootBones;

	/** Bones that the UpperBody slot drives (subtree roots). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FName> UpperBodyRootBones;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	FName PelvisBone = TEXT("Hips");

	/** Spine chain that takes back the hip turn so shoulders and head keep facing forward, root first. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FName> SpineBones;

	/** Bones that share the aim pitch (spine to head). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FName> AimBones;

	/** Seconds a state change crossfades. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float StateBlendTime = 0.2f;

	/** Most the hips turn toward a sideways or backward move direction (degrees). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float MaxHipYaw = 65.f;

	/** Seconds airborne before stepping off a ledge counts as falling. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float FallDelay = 0.22f;

	/** Air time after which touching down plays the landing. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float LandAfterAirTime = 0.3f;

	/** Foot IK (F3-05): feet follow uneven ground and the pelvis drops to reach the lower foot. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|FootIK")
	bool bFootIK = true;

	/** Left and right foot (ankle) bones; the two parents above each are the knee and the thigh. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|FootIK")
	TArray<FName> FootIKBones;

	/** Most a foot is moved up or down to meet the ground (cm). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|FootIK")
	float FootIKMaxOffset = 45.f;

	/** Most a foot tilts to lie flat on a slope (degrees). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|FootIK")
	float FootIKMaxTilt = 30.f;

	/** G-58: left and right hand bones that never go through the ground: the elbow bends more instead. Empty = off. The two parents above each are the forearm and the arm. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TArray<FName> GroundedHandBones;

	/** G-73: left and right hand bones that are put on what he pushes */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation|Push")
	TArray<FName> PushHandBones;

	/** Most aim pitch the spine shows (degrees). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	float MaxAimPitch = 55.f;

	/** Fired on the game thread when a foot touches down in the locomotion cycle. */
	FRYOnFootPlant OnFootPlant;

	/** Plays a one-shot over the upper body; the legs keep their locomotion. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Animation")
	UAnimMontage* PlayUpperBody(UAnimSequenceBase* Anim, float BlendIn = 0.08f, float BlendOut = 0.15f, float PlayRate = 1.f);

	/** G-61: the middle between the palms as the clip alone has them (the mesh component's space); null while nothing is carried */
	const FVector* GetCarryPalms() const { return bCarryPalms ? &CarryPalms : nullptr; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Animation|Debug")
	ERYAnimState GetAnimState() const { return DebugState; }

	/** "State=... Speed=... W=[...] Phase=... HipYaw=... Overlay=..." for tests. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Animation|Debug")
	FString GetAnimDebugString() const { return DebugText; }

	/** Every state entered since spawn, oldest first (capped). */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Animation|Debug")
	TArray<FString> GetStateHistory() const { return StateHistory; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Animation|Debug")
	int32 GetFootPlantCount() const { return FootPlantCount; }

	/** Measured step data of the moving samples, in Locomotion->Moving order. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Animation|Debug")
	TArray<FRYClipStride> GetMeasuredStrides() const { return MeasuredStrides; }

protected:
	/** Fill this frame's inputs from the owning pawn. */
	virtual void GatherInputs(FRYAnimInputs& Out) const {}

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
	/** Ground under each foot for the foot IK (game thread) */
	void TraceFeet(FRYAnimInputs& Inputs) const;
	virtual void NativePostEvaluateAnimation() override;
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	/** G-161: who dressed this body */
	TWeakObjectPtr<class UCOMP_Avatar> Avatar;

	/** G-167: what his body does shows on his face */
	void ShowOnFace(const FRYAnimInputs& Inputs, float DeltaSeconds);
	float FallingFor = 0.f;

	FVector CarryPalms = FVector::ZeroVector;
	bool bCarryPalms = false;

	UPROPERTY(Transient)
	ERYAnimState DebugState = ERYAnimState::Locomotion;

	UPROPERTY(Transient)
	FString DebugText;

	UPROPERTY(Transient)
	TArray<FString> StateHistory;

	UPROPERTY(Transient)
	int32 FootPlantCount = 0;

	UPROPERTY(Transient)
	TArray<FRYClipStride> MeasuredStrides;
};
