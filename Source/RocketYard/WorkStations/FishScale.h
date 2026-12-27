// Rocket Yard - G-163, G-166: the scale on the fishing shore. The use key lays what he holds onto the middle of its pan and takes it off again; what is thrown
// there comes to lie there too. Its digital display counts up to the weight, and a fish that has lain on it keeps its weight in its name. Beside it stands the board with the average weights (FRYSeaCatch: only heavier ones can hide gems).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Tactile/RYTactileFX.h"
#include "FishScale.generated.h"

class ACH_Prisoner;
class ACaveOddity;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;

UCLASS()
class ROCKETYARD_API AFishScale : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFishScale();
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** With empty hands: what lies on it goes into them */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** What lies on the pan now, on every machine; one thing at a time */
	ACaveOddity* GetPiece() const;
	/** Server: lays it tidily onto the middle of the pan; false = something lies there. By: who did it, he is told the weight */
	bool LayOn(ACaveOddity* Piece, ACH_Prisoner* By);
	/** Server: there is no room for it: down onto the ground before the scale */
	void PutBeside(ACaveOddity* Piece) const;
	/** What the display shows for this weight: "0,68" "12,4" "180,0" */
	static FString FiguresFor(float InKg);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") float GetKg() const { return Kg; }
	/** What stands on the display at this moment, on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") FString GetFigures() const { return Shown; }

protected:
	virtual void BeginPlay() override;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Pan;
	/** The frame of the dark window: X to the right of who reads it, Z up along the glass, Y towards him */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Window;
	/** Black behind the figures: the glass itself mirrors the bright sky */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Dark;
	/** Four figures of seven bars and the two places of the comma; a bar that is off still shows faintly */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UInstancedStaticMeshComponent> Bars;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Unit;

	UPROPERTY(ReplicatedUsing = OnRep_Kg) float Kg = 0.f;
	UFUNCTION() void OnRep_Kg();

private:
	void ServerWeigh();
	void BuildBars();
	void ShowFigures(const FString& Text);
	FString Shown;
	FRYSpring Swing;
	FVector PanRest = FVector::ZeroVector;
	float LookTimer = 0.f;
	float LyingFor = 0.f;
	/** Server: who laid it there, until he was told */
	TWeakObjectPtr<ACH_Prisoner> LaidBy;
	bool bStill = false;
};
