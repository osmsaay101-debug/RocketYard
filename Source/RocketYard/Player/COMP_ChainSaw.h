#pragma once

#include "CoreMinimal.h"
#include "Player/COMP_PowerTool.h"
#include "WorkStations/ChoppableTree.h"
#include "COMP_ChainSaw.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;

/**
 * G-84: the chainsaw for the trees, tool slot 6.
 *
 * While it runs the server cuts the tree the prisoner looks at and stands at (AChoppableTree::ApplySawCut).
 * In the wood the saw belongs to the tree, not to the view: each machine lays the bar into the cut that it draws in the
 * trunk, in the own view (GetViewPose) and in the hands of the others (GetPlaceInCut -> the body's arms follow it).
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_ChainSaw : public UCOMP_PowerTool
{
	GENERATED_BODY()

public:
	UCOMP_ChainSaw();

	static constexpr int32 ToolSlot = 6;
	virtual int32 GetSlot() const override { return ToolSlot; }
	virtual bool IsOwned() const override;
	virtual FTransform GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const override;

	virtual FVector GetEyeLean() const override { return EyeLean; }

	/** True while the bar is in a trunk: where the saw is then (world, real size) */
	bool GetPlaceInCut(FTransform& OutSaw) const;

	/** Measurements in the editor: seconds from the press until the tree in front of him falls, and the logs it will drop */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Fell(AChoppableTree* Tree);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "ChainSaw|Look") TObjectPtr<UStaticMesh> BarMesh;
	UPROPERTY(EditDefaultsOnly, Category = "ChainSaw|Look") TObjectPtr<UStaticMesh> LinkMesh;
	UPROPERTY(EditDefaultsOnly, Category = "ChainSaw|Look") TObjectPtr<UStaticMesh> BlurMesh;
	UPROPERTY(EditDefaultsOnly, Category = "ChainSaw|Look") TObjectPtr<UStaticMesh> ChipMesh;
	UPROPERTY(EditDefaultsOnly, Category = "ChainSaw|Look") TObjectPtr<UStaticMesh> SprayMesh;

	virtual void Work(double Now) override;
	virtual void MakeParts() override;
	virtual void ShowParts(bool bShow) override;
	virtual void UpdateFeel(float DeltaSeconds) override;
	virtual void UpdateSeen(float DeltaSeconds, const FTransform& Machine) override;
	virtual void TuneSound() override;
	virtual void AddViewMotion(FVector& Move, FRotator& Turn) const override;
	virtual void Debug_Own() override;
	virtual FString Debug_Say() const override;

private:
	/** One shaving on its way from the cut to the ground */
	struct FChip
	{
		FVector At = FVector::ZeroVector;
		FVector Speed = FVector::ZeroVector;
		float Age = 0.f;
		float Life = 0.f; // 0 = waits for its turn
		float Size = 1.f;
		float Turn = 0.f;
	};

	/** The standing tree he looks at; null when there is none */
	AChoppableTree* TreeAhead(FHitResult& OutHit) const;
	/** The owner's own machine: he steps up to the tree while the saw runs */
	void StepUp(const AChoppableTree& To);
	void UpdateCut(float DeltaSeconds);
	FTransform PlaceInCut() const;
	/** This point of the bar (cm from the fist) lies in the middle of the trunk */
	double BarMiddle() const;
	void MoveChain(float DeltaSeconds);
	void UpdateDust(float DeltaSeconds);

	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Bar;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Chain;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Blur;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Spray;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Chips;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SteelLook;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BlurLook;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SprayLook;

	TWeakObjectPtr<AChoppableTree> Tree;
	FRYSawCut Cut;
	FVector AimedAt = FVector::ZeroVector;
	/** What StepUp added to the keys */
	FVector Stepped = FVector::ZeroVector;
	/** The blade is in the wood */
	bool bInWood = false;
	/** How far the shown blade is in (cm); follows the tree's cut, which comes in steps */
	float ShownDepth = 0.f;
	/** 0 = as the arms hold it .. 1 = lies in the cut */
	float InCut = 0.f;
	/** 0 = upright .. 1 = tipped onto its side */
	float Tip = 0.f;
	/** The trunk that hides the bar in the own view, as the material knows it (cm) */
	float HiddenNow = 0.f;
	FVector EyeLean = FVector::ZeroVector;
	double NextLook = 0.0;
	double NextShake = 0.0;
	double NextLeaves = 0.0;

	TArray<FTransform> LinkPlaces;
	/** How far the chain has run (cm, within one piece of it) */
	float ChainAt = 0.f;
	TArray<FChip> Flying;
	TArray<FTransform> ChipPlaces;
	int32 NextChip = 0;
	float ChipsDue = 0.f;
	bool bChipsShown = false;
};
