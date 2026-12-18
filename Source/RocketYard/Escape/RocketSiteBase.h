#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "RocketSiteBase.generated.h"

class APC_PrisonerController;
class APlayerState;
class ARocketCabinDoor;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** F5-08: one prisoner's progress on fitting the next rocket part */
USTRUCT(BlueprintType)
struct FRocketAssemblyProgress
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	TObjectPtr<APlayerState> Player = nullptr;

	/** The part this progress is for (stale once the part is fitted by anyone) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	FName PartId = NAME_None;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 StepIndex = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 BoltsDone = 0;

	/** 0..1 */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	float Fuel = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bHolding = false;

	// Server only
	double PressStart = 0.0;
	double LastBoltTime = -100.0;
	double LastInputTime = -100.0;
};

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

	/** F5-05 / G-14: one chair per possible seat, in the cabin room (it rises with the rocket) */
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

	// ---- F5-08: fitting a part is a few real steps (bolts, welding, fuel), judged on the server ----
	// The client only sends key presses and releases. The server times holds and gaps on its own clock and fits the
	// part when the last step is done.

	/** The steps that fit this part (DT_RocketParts AssemblySteps) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	static TArray<ERocketAssemblyStep> GetAssemblySteps(FName PartId);

	/** Server: a press (true) or release (false) of the assembly key by this prisoner */
	void HandleAssemblyInput(APC_PrisonerController* Player, bool bPressed);

	/** This prisoner's progress on the current part; false when it has none */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool GetAssemblyProgressFor(const APlayerState* Player, FRocketAssemblyProgress& OutProgress) const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	int32 BoltsPerStep = 4;

	/** Bolts tightened faster than this apart strip and start over */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float BoltMinInterval = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float WeldMinHold = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float WeldMaxHold = 1.8f;

	/** Share of the tank filled per second of holding */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelPerSecond = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelMin = 0.8f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelMax = 0.95f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	TArray<FRocketAssemblyProgress> AssemblyProgress;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool DeliverRocketPart(APC_PrisonerController* Player, FName PartId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool InstallExtraSeat(APC_PrisonerController* Player, int32 SeatCost = 150);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void UpgradeSeatCapacity(int32 NewCapacity);

	/** Server: sits the player in a free chair of the cabin (PreferredSeat if it is free) and counts him as a passenger */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool BoardRocket(APC_PrisonerController* Player, int32 PreferredSeat = -1);

	/** G-14 server: [E] on a cabin spot (rocket door, cabin door, chair). Checks the distance the server measures and the rate */
	void UseCabinSpot(APC_PrisonerController* Player, ARocketCabinDoor* Spot);

	/** G-14 server: teleports the player into the cabin room (the rocket must be finished and on the pad) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool EnterCabin(APC_PrisonerController* Player);

	/** G-14 server: teleports the player out of the cabin, next to the rocket; a seated passenger stays */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool ExitCabin(APC_PrisonerController* Player);

	/** G-14: the actor is inside the cabin room */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsInCabin(const AActor* Actor) const;

	/** G-14: where the cabin room is in the world (it follows the rocket up at launch) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetCabinLocation() const;

	/** G-14 server: "yes" from the launch question. The player must be in the cabin at its console, the rocket ready
	 *  and no countdown running; someone must sit in a chair. Starts the short countdown to lift-off */
	bool ConfirmLaunch(APC_PrisonerController* Player);

	/** G-14 server: starts the countdown to lift-off (tests and ConfirmLaunch); false if it runs already or the rocket is not ready */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool StartLaunchCountdown(float Seconds);

	/** G-14 server: the passenger stands up from his chair and is no longer counted as boarded */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool LeaveRocketSeat(APC_PrisonerController* Player);

	/** G-14: seconds between "yes" on the console and lift-off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchConfirmDelay = 5.f;

	/** G-14: the [E] spots: 0 rocket door, 1 cabin door, 2 the console's launch button, 3.. the chairs (seat index i-3) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	ARocketCabinDoor* GetCabinSpot(int32 Index) const;

	/** G-14: how far (cm) from a cabin spot the server still takes its [E] */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float CabinUseDistance = 400.f;

	/** G-14: seconds between two cabin [E]s of one player */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float CabinUseInterval = 0.75f;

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

	/** F6-02: server; the rocket as the save left it */
	void ApplyLoadedStage(ERocketStage Stage, int32 SeatCapacity);

	/** G-16 server (admin panel): the rocket is finished at once, like after its last part; the island state shows
	 *  100 %. False if the rocket is already finished or has launched */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	bool AdminCompleteRocket();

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

	/** G-14: spawns the [E] spots on this machine and turns them on/off with the rocket's state */
	void SpawnCabinSpots();
	void UpdateCabinSpots();
	/** G-14 server: the free chair to sit in, INDEX_NONE if all are taken */
	int32 FindFreeSeat(int32 PreferredSeat) const;
	FVector GetOutsideSpot() const;

	/** G-14: the cabin room, far from the island; the chairs are inside it */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> CabinRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> CabinMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> CabinConsole;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> CabinWindowBlock;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TArray<TObjectPtr<UPointLightComponent>> CabinLights;

	UPROPERTY(Transient)
	TArray<TObjectPtr<ARocketCabinDoor>> CabinSpots;

	/** Server: when each player last used a cabin spot */
	TMap<TWeakObjectPtr<APlayerState>, double> LastCabinUse;

	FVector RocketRestLocation = FVector::ZeroVector;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> FrameMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> HullMesh;

	UPROPERTY(Transient)
	TObjectPtr<AActor> FinishedRocket;
};
