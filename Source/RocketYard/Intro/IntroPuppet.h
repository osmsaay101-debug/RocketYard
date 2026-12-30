// Rocket Yard - G-309: a prisoner or a guard who plays in a film scene. Every machine has its own; it goes where the scene puts it.
#pragma once

#include "CoreMinimal.h"
#include "Animation/ABP_Guard.h"
#include "Animation/ABP_Prisoner.h"
#include "GameFramework/Actor.h"
#include "IntroPuppet.generated.h"

class UCOMP_Avatar;
class UCOMP_Footsteps;
class USkeletalMeshComponent;
class UStaticMeshComponent;

UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UIntroPrisonerAnim : public UABP_Prisoner
{
	GENERATED_BODY()

protected:
	virtual void GatherInputs(FRYAnimInputs& Out) const override;
};

UCLASS(Transient, NotBlueprintable)
class ROCKETYARD_API UIntroGuardAnim : public UABP_Guard
{
	GENERATED_BODY()

protected:
	virtual void GatherInputs(FRYAnimInputs& Out) const override;
};

UCLASS(NotPlaceable, Transient)
class ROCKETYARD_API AIntroPuppet : public AActor
{
	GENERATED_BODY()

public:
	AIntroPuppet();
	virtual void Tick(float DeltaSeconds) override;

	void DressAsPrisoner(const FRYAvatar& Look);
	void DressAsGuard(int32 Which);
	/** G-315: his hands together before him, in handcuffs */
	void PutInCuffs();

	/** Its soles stand at Feet */
	void Put(const FVector& Feet, float Yaw, const FVector& Walks);
	void Fill(FRYAnimInputs& Out) const;

	/** UABP_Guard::Acts, INDEX_NONE: none */
	int32 Act = INDEX_NONE;
	ERYAvatarMood Mood = ERYAvatarMood::Calm;

private:
	void OnStep(bool bLeft);
	/** The cuffs go where the wrists are now, the chain hangs between them */
	void MoveCuffs();

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Body;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCOMP_Avatar> Avatar;
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCOMP_Footsteps> Footsteps;

	/** Left, right */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Cuffs;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Links;

	FVector Velocity = FVector::ZeroVector;
	TWeakObjectPtr<URYCharacterAnimInstance> Bound;
};
