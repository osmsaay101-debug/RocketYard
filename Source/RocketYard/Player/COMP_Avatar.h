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

	/** What the skin of the older arms (arm wrestling) is multiplied by to look like this body's */
	FLinearColor GetSkinTint() const;

	/** The first colour of the worn top, alpha 1; alpha 0: no top (yet) */
	FLinearColor GetTopColor() const;

	/** How far the belly reaches forward, compared with the ordinary body's (1) */
	float GetBellyGrowth() const;

	/** Degrees the upper arms stay away from the body at least, so that a big belly does not swallow them */
	float GetArmSpread() const;

	/** The parts are seen by the same people and lit by the same lamps as the leader. Goes by itself a few times per second */
	void SyncWithLeader();

	/** Something about the clothes has changed: card and headlamp may have moved */
	FSimpleMulticastDelegate OnDressed;

	/** Closes the eyes now and then */
	bool bBlinks = true;

	static USkeletalMesh* BodyMesh();
	static USkeletalMesh* OwnArmsMesh();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;

private:
	/** What a slot shows, hats that swallow the hair counted in */
	const FRYAvatarPartRow* RowOf(ERYAvatarSlot Slot) const;
	void PutOn();
	void ApplyShapes();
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
	bool bAtOnce = false;
	bool bUnseen = false;
};
