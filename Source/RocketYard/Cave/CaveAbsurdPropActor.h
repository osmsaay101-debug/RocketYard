#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CaveAbsurdPropActor.generated.h"

class ACaveNoiseManager;
class UAudioComponent;
class USphereComponent;
class USoundBase;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ECaveAbsurdPropType : uint8
{
	RustyAirhorn		UMETA(DisplayName = "Pasli Havali Korna"),
	SF6Canister			UMETA(DisplayName = "SF6 Agir Gaz Tupu (Ses Kalinlastirir)"),
	SlipperyOilCan		UMETA(DisplayName = "Kaygan Yag Tenekesi"),
	FoolsDiamond		UMETA(DisplayName = "Sahte Elmas ($1)"),
	OldPrisonRadio		UMETA(DisplayName = "Eski Hapishane Radyosu"),
	GoldenTooth			UMETA(DisplayName = "Altin Dis Antika"),
	SnareDrum			UMETA(DisplayName = "Trampet")
};

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveAbsurdPropActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveAbsurdPropActor();

	virtual void BeginPlay() override;
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|CaveProps")
	TObjectPtr<UStaticMeshComponent> PropMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|CaveProps")
	TObjectPtr<USphereComponent> EffectTrigger;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|CaveProps")
	TObjectPtr<UAudioComponent> PropAudio;

	UPROPERTY(ReplicatedUsing = OnRep_PropState, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CaveProps")
	ECaveAbsurdPropType PropType = ECaveAbsurdPropType::OldPrisonRadio;

	UPROPERTY(ReplicatedUsing = OnRep_PropState, BlueprintReadOnly, Category = "RocketYard|CaveProps")
	bool bIsActivated = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|CaveProps")
	int32 UsesRemaining = 3;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|CaveProps")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CaveProps")
	TObjectPtr<USoundBase> RadioMusicSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CaveProps")
	TObjectPtr<USoundBase> AirhornSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|CaveProps")
	TObjectPtr<USoundBase> SnareDrumSound;

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayAirhornBlast();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlaySnareDrum();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_PropState();

	UFUNCTION()
	void HandleOilOverlap(
		UPrimitiveComponent* OverlappedComp,
		AActor* OtherActor,
		UPrimitiveComponent* OtherComp,
		int32 OtherBodyIndex,
		bool bFromSweep,
		const FHitResult& SweepResult);

private:
	void ApplyPropVisualsAndAudio();
	void ResolveDefaultAssets();
	double LastOilSlipTime = -10.0;
};
