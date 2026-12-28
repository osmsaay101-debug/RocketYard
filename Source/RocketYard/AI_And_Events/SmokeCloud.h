// Rocket Yard - G-240: the cloud of a smoke bomb from the black market. No guard sees through it, and whoever was chasing somebody
// loses him in it. It only hides: nobody coughs, falls or is hurt.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SmokeCloud.generated.h"

class ULocalFogVolumeComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;

UCLASS()
class ROCKETYARD_API ASmokeCloud : public AActor
{
	GENERATED_BODY()

public:
	ASmokeCloud();

	/** Server: smoke comes out there for as long as FWatchRulesRow says */
	static ASmokeCloud* Open(UWorld* World, const FVector& Where);
	/** The line from one place to the other goes through smoke that is thick enough (server; the others know their own clouds) */
	static bool Hides(const UWorld* World, const FVector& From, const FVector& To);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** How far it reaches now (cm), and how thick it is (0..1) */
	float GetRadius() const;
	float GetThick() const;

private:
	float Age() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Smoke") TObjectPtr<USceneComponent> Middle;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Smoke") TObjectPtr<ULocalFogVolumeComponent> Fog;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Billows;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Look;
	UPROPERTY() TObjectPtr<UStaticMesh> BillowMesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> BillowMaterial;

	/** Server time it was opened */
	UPROPERTY(Replicated) float OpenedAt = 0.f;
};
