#pragma once

#include "CoreMinimal.h"
#include "Player/COMP_PowerTool.h"
#include "COMP_Sickle.generated.h"

class UAnimSequence;

/**
 * G-85: the sickle for the cornfield, tool slot 7. No motor: while the button is held one swing follows the other, and a
 * swing that has begun is always finished.
 *
 * When the blade meets the corn the server cuts what stands before him (ADenseCornfieldManager::CutCorn) and gives him the
 * cobs. His corn basket hangs on his back while the sickle is out (ACaveOddity::OnBackOf), so they go straight into it.
 * The swing itself each machine draws from the one switch of UCOMP_PowerTool: the own view here, the body by its clip.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_Sickle : public UCOMP_PowerTool
{
	GENERATED_BODY()

public:
	UCOMP_Sickle();

	static constexpr int32 ToolSlot = 7;
	/** One swing, and when the blade meets the corn in it (s); the body's clips are made for these */
	static constexpr float SwingSeconds = 0.8f;
	static constexpr float MeetsAt = 0.3f;

	virtual int32 GetSlot() const override { return ToolSlot; }
	virtual bool IsOwned() const override;
	virtual void SetHeld(bool bHeld) override;
	virtual FTransform GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const override;
	/** The free left hand of the own view goes along with the swing (hand space) */
	FVector GetLeftHandSway() const;
	/** How it rests in the own view */
	static FRotator RestingPose();

	/** Measurements in the editor: he mows one basket full in straight lanes. Seconds, swings, cobs */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Mow(int32 Cobs, float WalkSpeed);

protected:
	/** How far before him the corn falls (cm), and how far to either side (degrees) */
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Work") float Reach = 230.f;
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Work") float HalfAngle = 65.f;
	/** Cobs from the plain corn of the field, per cluster that falls; what is less than one is kept for the next swing */
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Work") float CobsPerCluster = 0.4f;
	/** Cobs from one of the ripe stalks (by hand it gives one) */
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Work") int32 CobsPerRipe = 2;
	/** One swing that brought corn wakes a mole as often as this (by hand: 0.2 for each cob) */
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Work") float MoleChance = 0.1f;

	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Look") TObjectPtr<UAnimSequence> SwingClips[2];
	UPROPERTY(EditDefaultsOnly, Category = "Sickle|Sound") TArray<TObjectPtr<USoundBase>> SwingSounds;

	virtual bool MayCarry(const AActor& Thing) const override;
	virtual void Work(double Now) override;
	virtual void MakeParts() override {}
	virtual void UpdateFeel(float DeltaSeconds) override;
	virtual void AddViewMotion(FVector& Move, FRotator& Turn) const override {}
	virtual FString Debug_Say() const override;

private:
	/** Server: one swing meets the corn. Gives how many cobs it brought */
	int32 Reap();
	void BeginSwing(float Already);
	/** This machine's swing meets the corn (looks only) */
	void Meet();
	/** The time in the swing as it is drawn: the blade sticks for a moment in the corn */
	float ShownTime() const;

	/** Seconds in the swing on this machine; below 0 = none */
	float Swing = -1.f;
	int32 SwingCount = 0;
	/** Own machine: the button is up, but the swing is not over */
	bool bLetGo = false;
	/** 1 when this swing has met corn */
	bool bBit = false;
	/** Server */
	float CobsDue = 0.f;
};
