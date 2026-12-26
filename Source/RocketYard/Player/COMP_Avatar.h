#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/RYAvatarTypes.h"
#include "COMP_Avatar.generated.h"

class UMeshComponent;
class URYFirstPersonHands;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FStreamableHandle;

/**
 * G-161: dresses a body. The leader is the skeletal mesh somebody already has (the prisoner's, a guard's, a trader's): it becomes the shared body, and every
 * worn part is one more mesh that follows it. Shapes are morph targets of the leader; the parts have the same ones. Looks only, on every machine for itself:
 * what somebody looks like is replicated by whoever owns this component.
 */
UCLASS(ClassGroup = (RocketYard))
class ROCKETYARD_API UCOMP_Avatar : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Avatar();

	/** Whom to dress; before Wear. bInAtOnce: load what is missing right now (menus, tools) instead of in the background */
	void SetLeader(USkeletalMeshComponent* InLeader, bool bInAtOnce = false);

	/** The first-person hands that get this skin and these sleeves */
	void SetOwnHands(URYFirstPersonHands* InHands);

	/** All his textures at full size for so many seconds: for a picture of him, which the streaming does not see */
	void Sharpen(float Seconds) const;

	/** Puts the look on; the same look again costs nothing. False: not set, or the body is not imported */
	bool Wear(const FRYAvatar& InLook);

	/** For guards and traders: dressed on the spot as this row of DT_AvatarPresets. Null when there is no such row (then nothing changed) */
	static UCOMP_Avatar* Dress(USkeletalMeshComponent* Leader, FName Preset, bool bInAtOnce = false);

	/** The avatar that dresses this mesh; null: none */
	static UCOMP_Avatar* Of(const USkeletalMeshComponent* Leader);

	const FRYAvatar& GetLook() const { return Look; }

	/** False while he waits unseen for his first clothes: the bare body has no trunk and no legs */
	bool IsDressed() const { return !bUnseen; }

	/** The worn part; null: the slot is empty or still loading */
	USkeletalMeshComponent* GetPart(ERYAvatarSlot Slot) const { return Parts[static_cast<int32>(Slot)]; }

	/** The number card of the worn top with the body's shapes on it, in the leader's rest pose: X out of the card, Z up. False: this top has none */
	bool GetCard(FTransform& OutCard) const;

	/** How far the headlamp moves from its place on the first prisoner's head (rest pose, cm) and how large it is worn */
	void GetHeadlamp(FVector& OutShift, float& OutScale) const;

	/** The skin colour M_Avatar takes, for arms that are not his body's own (arm wrestling) */
	FLinearColor GetSkinTone() const;

	/** The worn top reaches past the elbows */
	bool HasLongSleeves() const;

	/** The first colour of the worn top, alpha 1; alpha 0: no top (yet) */
	FLinearColor GetTopColor() const;

	/** How far the belly reaches forward, compared with the ordinary body's (1) */
	float GetBellyGrowth() const;

	/** Degrees the upper arms stay away from the body at least, so that a big belly does not swallow them */
	float GetArmSpread() const;

	/** G-167: fat, belly and bulk (0 .. 1 each): what makes the trunk wider than the plain one the clips were made for */
	FVector3f GetBodyShape() const;

	/** The parts are seen by the same people and lit by the same lamps as the leader. Goes by itself a few times per second */
	void SyncWithLeader();

	/** Something about the clothes has changed: card and headlamp may have moved */
	FSimpleMulticastDelegate OnDressed;

	/** G-167: his face lives: he blinks, looks round and at whoever stands before him, moves his lips with his voice and shows moods */
	bool bFaceMoves = true;

	/** Who looks at him, if not the player's own camera: the picture of the character editor */
	TWeakObjectPtr<const USceneComponent> Viewer;

	/** A mood for so many seconds; it goes before what his body does. By: how much of it, 0 .. 1. Looks only, on this machine */
	void Show(ERYAvatarMood Mood, float Seconds, float By = 1.f, float Delay = 0.f);

	/** What his body is doing; the anim graph says it every frame */
	void SetBodyMood(ERYAvatarMood Mood, float By = 1.f) { BodyMood = Mood; BodyMoodBy = By; }

	/** Whoever stands near enough and sees him fall laughs */
	static void LaughAt(const AActor* Fallen);

	/** For pictures and tests: this face at once and without waiting for a tick. InVoice: 0 .. 1, how wide he talks */
	UFUNCTION(BlueprintCallable, Category = "Test")
	void Freeze(ERYAvatarMood Mood, float By = 1.f, float InVoice = 0.f);

	static USkeletalMesh* BodyMesh();
	static USkeletalMesh* OwnArmsMesh();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;

private:
	/** What a slot shows, hats that swallow the hair counted in */
	const FRYAvatarPartRow* RowOf(ERYAvatarSlot Slot) const;
	void PutOn();
	void ApplyShapes();
	/** The shapes a face moves for its moods (COMP_Avatar.cpp, EFace) */
	static constexpr int32 NumFace = 12;
	void MoveFace(float DeltaTime);
	void GoalOf(ERYAvatarMood Mood, float By, float Now, float (&Goal)[NumFace]) const;
	/** Where his eyes go: at the one who looks at him from near by, or somewhere */
	void Glance(const FVector& From, float DeltaTime);
	/** Face, own shapes and lids together on the body, the eyebrows and the beard */
	void PutFace();
	void Paint(UMeshComponent* On, ERYAvatarSlot Slot) const;
	void DressHands();

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> Leader;

	UPROPERTY(Transient)
	TObjectPtr<URYFirstPersonHands> OwnHands;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> Parts[FRYAvatar::NumSlots];

	FRYAvatar Look;
	TSharedPtr<FStreamableHandle> Loading;
	FVector LeaderScale = FVector::OneVector;
	float NextBlink = 2.f;
	float BlinkAge = -1.f;

	float Face[NumFace] = {};
	/** What the meshes have */
	float Put[NumFace + 1];
	float Shut = 0.f;
	float Voice = 0.f;
	/** How much of his own crooked mouth and eyebrow is left in this mood */
	float OwnGrin = 1.f;
	FVector2f Gaze = FVector2f::ZeroVector;
	float NextGlance = 0.f;
	ERYAvatarMood BodyMood = ERYAvatarMood::Calm;
	ERYAvatarMood ShownMood = ERYAvatarMood::Calm;
	float BodyMoodBy = 1.f;
	float ShownBy = 1.f;
	float ShownFor = 0.f;
	float ShownIn = 0.f;
	float SinceSync = 0.f;
	TWeakObjectPtr<class UVOIPTalker> Talker;
	bool bAtOnce = false;
	bool bUnseen = false;
};
