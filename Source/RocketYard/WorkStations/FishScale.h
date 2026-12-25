// Rocket Yard - G-163: the scale on the fishing shore. Whatever goods lie on its pan are weighed; the needle swings there, and a fish that has
// lain on it keeps its weight in its name. Beside it stands the board with the average weights (FRYSeaCatch: only heavier ones can hide gems).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Tactile/RYTactileFX.h"
#include "FishScale.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class ROCKETYARD_API AFishScale : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFishScale();
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// Nothing is pressed on it: its line only says what it shows
	virtual void Interact_Implementation(AController* Interactor) override {}
	virtual FText GetInteractPrompt_Implementation() const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") float GetKg() const { return Kg; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Pan;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Needle;
	/** The same in figures, on the dial */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UTextRenderComponent> Figures;

	/** What the dial goes up to, and how far the needle turns until there */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Fishing") float FullKg = 50.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Fishing") float FullDegrees = 300.f;
	/** What counts as on the pan: this far from its middle, and this high above it (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Fishing") float PanHalfLength = 38.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Fishing") float PanHalfWidth = 24.f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Fishing") float PanHeight = 55.f;

	UPROPERTY(ReplicatedUsing = OnRep_Kg) float Kg = 0.f;
	UFUNCTION() void OnRep_Kg();

private:
	void ServerWeigh();
	FRYSpring Swing;
	FVector PanRest = FVector::ZeroVector;
	float LookTimer = 0.f;
	float LyingFor = 0.f;
	bool bStill = false;
};
