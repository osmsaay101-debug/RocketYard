#pragma once

#include "CoreMinimal.h"
#include "Player/COMP_PowerTool.h"
#include "COMP_SoilVacuum.generated.h"

class ADailyCave;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;

/**
 * G-83: the soil vacuum of the mine, tool slot 5.
 *
 * While it runs the server takes the soil out of the wall the prisoner looks at (ADailyCave::ServerSuck), in the rhythm of
 * DT_DailyCave (Vacuum*). Fan, needle, the soil in the jar and in the air are each machine's own.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_SoilVacuum : public UCOMP_PowerTool
{
	GENERATED_BODY()

public:
	UCOMP_SoilVacuum();

	static constexpr int32 ToolSlot = 5;
	virtual int32 GetSlot() const override { return ToolSlot; }
	virtual bool IsOwned() const override;

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> FanMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> NeedleMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> SoilMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> AirMesh;
	UPROPERTY(EditDefaultsOnly, Category = "Vacuum|Look") TObjectPtr<UStaticMesh> ClodMesh;

	virtual void Work(double Now) override;
	virtual void MakeParts() override;
	virtual void ShowParts(bool bShow) override;
	virtual void UpdateFeel(float DeltaSeconds) override;
	virtual void UpdateSeen(float DeltaSeconds, const FTransform& Machine) override;
	virtual void TuneSound() override;
	virtual void Debug_Own() override;
	virtual FString Debug_Say() const override;

private:
	/** One lump of soil on its way from the wall into the mouth */
	struct FClod
	{
		FVector From = FVector::ZeroVector; // where it left the wall, world
		FVector2D In = FVector2D::ZeroVector; // where it goes in, the machine's space across the mouth
		float Way = 1.f;                    // 0 = at the wall, 1 = inside
		float Pace = 1.f;
		float Size = 1.f;
		float Turn = 0.f;
		bool bOn = false;
	};

	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Fan;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Needle;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Soil;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Air;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Clods;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AirLook;

	TArray<FClod> Flying;
	TArray<FTransform> ClodPlaces;
	bool bClodsShown = false;
	bool bSoilAhead = false;
	double NextLook = 0.0;
	FVector AimedAt = FVector::ZeroVector;
	FVector AimedFrom = FVector::ZeroVector;
	/** How near a hidden place is: the motor runs free there and sings higher */
	float Free = 0.f;
	/** Soil in the jar; full, the press goes down on it */
	float Fill = 0.28f;
	float Press = 0.f;
	float FanTurn = 0.f;
	float SoilTurn = 0.f;
	double NextTug = 0.0;
	bool bPuffNow = false;
};
