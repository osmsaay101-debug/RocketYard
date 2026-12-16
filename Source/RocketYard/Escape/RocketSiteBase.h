#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "RocketSiteBase.generated.h"

class APC_PrisonerController;
class APlayerState;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API ARocketSiteBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketSiteBase();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_CurrentStage, BlueprintReadOnly, Category = "RocketYard|Escape")
	ERocketStage CurrentStage = ERocketStage::Stage0_Empty;

	UPROPERTY(ReplicatedUsing = OnRep_CurrentStage, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	int32 MaxSeatCapacity = 4;

	/** F5-05: one chair per possible seat, fixed inside the finished rocket (they rise with it) */
	static constexpr int32 MaxSeats = 10;

	/** F5-05: the seat a boarded prisoner sits in (index into SeatedPrisoners); null if there is none */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	USceneComponent* GetSeatComponent(int32 SeatIndex) const;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	TArray<TObjectPtr<APlayerState>> SeatedPrisoners;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bLaunchCountdownActive = false;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchCountdownRemaining = 30.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bHasLaunched = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> RocketPartsTable;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool CompleteAssemblyStep(APC_PrisonerController* Player, FName PartId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool DeliverRocketPart(APC_PrisonerController* Player, FName PartId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool InstallExtraSeat(APC_PrisonerController* Player, int32 SeatCost = 150);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void UpgradeSeatCapacity(int32 NewCapacity);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool BoardRocket(APC_PrisonerController* Player);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void ExecuteRocketLaunch();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_TriggerLaunchFX();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** The part the next assembly step needs; NAME_None once the rocket is complete (F5-04: from DT_RocketParts) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FName GetNextPartId() const;
	static FString GetPartLabel(FName PartId);

	/** F5-04: the part is bought (in the team's rocket parts) or already built into the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOwnedOrInstalled(FName PartId) const;

	/** F5-04: the team has the part waiting to be installed */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPartReady(FName PartId) const;

	/** F5-04: true for an item id that is a rocket part in DT_RocketParts */
	static bool IsRocketPartId(FName PartId);
	/** F5-04: the stage a part opens, from DT_RocketParts; false if it is not a rocket part */
	static bool GetStageForPart(FName PartId, ERocketStage& OutStage);

protected:
	UFUNCTION()
	void OnRep_CurrentStage();

	void ShowMatchResults();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ConsoleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> ConsoleLight;

	/** The half-built rocket on the pad; the finished one is the rocket placed in the map */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> StageMesh;

	/** F5-05: rocket seats; attached to the finished rocket at BeginPlay on every machine */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> SeatMeshes;

	void AttachSeatsToRocket();

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> FrameMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> HullMesh;

	UPROPERTY(Transient)
	TObjectPtr<AActor> FinishedRocket;
};
