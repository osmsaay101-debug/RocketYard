// Rocket Yard - G-163, G-166: the scale on the fishing shore. The use key lays what he holds onto the middle of its pan and takes it off again; what is thrown
// there comes to lie there too. The needle swings to its weight, and a fish that has lain on it keeps its weight in its name. Beside it stands the board with the average weights (FRYSeaCatch: only heavier ones can hide gems).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Tactile/RYTactileFX.h"
#include "FishScale.generated.h"

class ACH_Prisoner;
class ACaveOddity;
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

	/** With empty hands: what lies on it goes into them */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** What lies on the pan now, on every machine; one thing at a time */
	ACaveOddity* GetPiece() const;
	/** Server: lays it tidily onto the middle of the pan; false = something lies there. By: who did it, he is told the weight */
	bool LayOn(ACaveOddity* Piece, ACH_Prisoner* By);
	/** Server: there is no room for it: down onto the ground before the scale */
	void PutBeside(ACaveOddity* Piece) const;
	/** Degrees the needle turns from 0 to this weight. The first five kilos have more than half of the dial: most fish are that light */
	static float DegreesFor(float InKg);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Fishing") float GetKg() const { return Kg; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Pan;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Needle;
	/** The same in figures, on the dial */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UTextRenderComponent> Figures;

	UPROPERTY(ReplicatedUsing = OnRep_Kg) float Kg = 0.f;
	UFUNCTION() void OnRep_Kg();

private:
	void ServerWeigh();
	FRYSpring Swing;
	FVector PanRest = FVector::ZeroVector;
	float LookTimer = 0.f;
	float LyingFor = 0.f;
	/** Server: who laid it there, until he was told */
	TWeakObjectPtr<ACH_Prisoner> LaidBy;
	bool bStill = false;
};
