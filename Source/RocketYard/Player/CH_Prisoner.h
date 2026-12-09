#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "CH_Prisoner.generated.h"

class UCameraComponent;
class UCOMP_PrisonerStash;
class USceneComponent;
class UInputMappingContext;
class UInputAction;
class UAnimSequence;
struct FInputActionValue;

UCLASS()
class ROCKETYARD_API ACH_Prisoner : public ACharacter
{
	GENERATED_BODY()

public:
	ACH_Prisoner();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Player")
	UCOMP_PrisonerStash* GetStashComponent() const { return StashComponent; }

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Interaction")
	void Server_TryInteract();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Chaos")
	void Server_MeleeShove();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_AttachCarriedActor(AActor* TargetActor);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_DropCarriedActor();

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Camera")
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Player")
	TObjectPtr<UCOMP_PrisonerStash> StashComponent;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<USceneComponent> CarryAttachPoint;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<AActor> CarriedActor;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Interaction")
	float InteractRange = 250.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Chaos")
	float ShoveRange = 180.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputMappingContext> DefaultMappingContext;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> JumpAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> InteractAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Input")
	TObjectPtr<UInputAction> ShoveAction;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> IdleAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> WalkAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> RunAnim;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ActiveLocomotionAnim;

	void UpdateLocomotionAnimation();
	void EnsureFallbackInputSetup();
	void ApplyDefaultInputMappingContext();
	void HandleMove(const FInputActionValue& Value);
	void HandleLook(const FInputActionValue& Value);
	void HandleInteract();
	void HandleShove();
};
