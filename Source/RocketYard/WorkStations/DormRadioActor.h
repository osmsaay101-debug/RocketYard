#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "DormRadioActor.generated.h"

class UStaticMeshComponent;
class UBoxComponent;
class UAudioComponent;
class UPointLightComponent;
class USoundWave;

/**
 * Interactive Retro Prison Radio placed inside Dorm Cell #1.
 * Pressing [E] toggles music playback (replicated to all players) with 3D spatial attenuation
 * and a warm glowing dial light + subtle beat bounce.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ADormRadioActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADormRadioActor();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Turn; }

	UPROPERTY(ReplicatedUsing = OnRep_IsPlaying, BlueprintReadOnly, Category = "RocketYard|DormRadio")
	bool bIsPlaying = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DormRadio")
	TObjectPtr<USoundWave> RadioTrack;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DormRadio")
	TObjectPtr<UStaticMeshComponent> RadioMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DormRadio")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DormRadio")
	TObjectPtr<UAudioComponent> MusicAudio;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DormRadio")
	TObjectPtr<UPointLightComponent> DialLight;

	UFUNCTION()
	void OnRep_IsPlaying();

	void RefreshPlaybackState();
};
