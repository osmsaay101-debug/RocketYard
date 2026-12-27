#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Escape/RocketFlight.h"
#include "Escape/RocketHush.h"
#include "Tactile/RYTactileFX.h"
#include "RocketSiteBase.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class APlayerState;
class ARocketChair;
class ARocketLaunchButton;
class ARocketPrelaunchFX;
class ARocketCargo;
class ARocketDelivery;
class ARocketFitSpot;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
struct FRocketPartRow;
struct FRYSavedChair;
struct FRYSavedFit;

/**
 * G-53: the scrap rocket on its pad, the scaffold round it, the console, the chairs and the launch.
 * - From the first day a skeleton stands here. Twelve parts of DT_RocketParts go on, three in each stage, in any order within the stage.
 *   G-217: each is ordered from the smuggler; the night after a helicopter drops it through the crater (ARocketDelivery). G-218: it is carried
 *   by hand (ARocketCargo) to its place on the rocket (ARocketFitSpot) and G-219: fitted there in a game of its own (RocketFitRules.h).
 * - G-216: the scaffold (RocketScaffold.cpp): stairs, three decks and a plank from each to the rocket; the planks fold up for the launch.
 * - The room in the rocket is real: up to deck 1, over its plank, through the door. Up to eight chairs (ARocketChair) are carried in and tied
 *   down there; nothing is teleported.
 * - G-160: the work is loud; too loud and a guard listens behind the hidden door (RocketHush.h, RocketCrew.cpp).
 * - With all parts on: the red button at the helm asks, counts down, the door shuts and whoever sits in a chair flies.
 * Everything that flies hangs on RocketRoot; every machine moves it by itself, from the server's time of the ignition (G-173, RocketFlight.h).
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ARocketSiteBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketSiteBase();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static constexpr int32 PartCount = 12;
	/** Parts that have to be on before the next stage is worked at */
	static constexpr int32 TasksPerStage = 3;
	/** The places on the rocket's floor, and the most chairs a team can own */
	static constexpr int32 MaxSeats = 8;

	/** Bit n-1: part n is on the rocket */
	UPROPERTY(ReplicatedUsing = OnRep_PartsMask, BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 PartsMask = 0;

	/** How many are on, 0..PartCount */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 PartsBuilt = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPart(int32 Number) const { return Number >= 1 && Number <= PartCount && (PartsMask & (1 << (Number - 1))) != 0; }

	/** It belongs to the stage worked at now and is not on yet */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOpen(int32 Number) const { return Number >= 1 && Number <= PartCount && !HasPart(Number) && (Number - 1) / TasksPerStage == GetWorkStage(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsFinished() const { return PartsBuilt >= PartCount; }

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

	/** Server: the part of this number goes on, whoever brought it. False if it is on already or its stage has not come */
	bool FitPart(APC_PrisonerController* Player, int32 Number);

	/** Server: the parts that were ordered for this night are on their way; called at nightfall */
	void ServerSendOrders();
	/** Server: they are there now, each as a load of its own round the pallet (ARocketDelivery) */
	void ServerUnpack(const TArray<uint8>& Numbers);
	/** Where a load can lie beside the pallet (world) */
	FTransform FindCargoSpot(const AActor* Ignored) const;
	/** Where the pallet lands (world, on the cave's floor) */
	FTransform GetDropPlace() const;

	ARocketFitSpot* GetFitSpot(int32 Number) const;
	/** G-13: the admin "all items, unlimited" cheat has every part without a load */
	bool HasFreeParts(const APC_PrisonerController* Player) const;
	/** How the boards of this rocket's fitting games are laid out: the server throws it once */
	int32 GetFitLook() const { return TaskLook; }

	// ---- G-160: the noise the work makes (RocketCrew.cpp)

	/** Every machine: a guard is behind the door, nobody may make a noise */
	bool IsHushed() const { return FRYHushLogic::IsHush(Hush.Phase); }
	/** Server: something was Loud loud in the silo (0..100 of DT_RocketCrew NoiseFull) */
	void ServerNoise(float Loud);
	/** So near to the rocket's pad that the guard would hear him */
	bool IsInSilo(const AActor* Actor) const;
	/** Every machine: how loud it is, 0..1 */
	float GetNoise() const { return Hush.Phase == ERYHush::Calm ? Hush.Noise / 100.f : 0.f; }

	/** The stage worked at now, 0..3: the first that misses a part */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetWorkStage() const;

	/** Parts on in that stage; all of them once the rocket is finished */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetStageTasksDone() const;

	// ---- the chairs ----

	/** Server: a chair for the team, beside the rocket. False if it has all eight */
	bool ServerAddChair();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 CountChairs(bool bOnlyTied) const;

	/** Place Slot (0..7) on the rocket's floor, relative to RocketRoot */
	static FTransform GetChairSlot(int32 Slot);

	/** The free place nearest to Near (world), INDEX_NONE if all are taken */
	int32 FindFreeSlot(const FVector& Near) const;

	/** Where a loose chair can stand beside the rocket (world) */
	FTransform FindDeliverySpot(const AActor* Ignored) const;

	/** Everything of the rocket that flies */
	USceneComponent* GetRocketRoot() const { return RocketRoot; }
	/** What stays: where the rocket stood */
	USceneComponent* GetPadRoot() const { return PadRoot; }

	/** G-173: seconds since the motors were lit, as this machine shows it; below 0 before that */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetFlightSeconds() const { return static_cast<float>(FlightSeconds); }
	/** How high it is above its pad (cm), as this machine shows it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetFlightHeight() const { return static_cast<float>(Flight.Height); }
	/** It is out of sight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsFlightOver() const { return FlightSeconds >= FRocketFlightRow::Get().Total(); }
	const FRYFlightState& GetFlight() const { return Flight; }

	/** On the rocket's floor or in the air right above it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsInRocket(const AActor* Actor) const;

	/** Server: sits the player in this tied-down chair and counts him as a passenger */
	bool BoardRocket(APC_PrisonerController* Player, ARocketChair* Chair);

	/** Server: "yes" from the launch question. The player must be in the rocket at its helm, the rocket finished
	 *  and no countdown running; someone must sit in a chair. Starts the short countdown to lift-off */
	bool ConfirmLaunch(APC_PrisonerController* Player);

	/** Server: starts the countdown to lift-off (tests and ConfirmLaunch); false if it runs already or the rocket is not ready */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool StartLaunchCountdown(float Seconds);

	/** Server: the passenger stands up from his chair and is no longer counted as boarded */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool LeaveRocketSeat(APC_PrisonerController* Player);

	/** Server: [E] on the red button at the helm */
	void UseLaunchButton(APC_PrisonerController* Player);

	/** Server: true if Player used a chair or the button less than UseInterval ago; else notes the time */
	bool WasUsedJustNow(const APC_PrisonerController* Player);

	/** G-14: seconds between "yes" on the console and lift-off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchConfirmDelay = 5.f;

	/** How far (cm) from the button and the chairs the server still takes an [E] */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float UseDistance = 320.f;

	/** Seconds between two of them by one player */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float UseInterval = 0.4f;

	/** A chair carried farther than this (cm) from the rocket goes back beside it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float ChairLeash = 2200.f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void ExecuteRocketLaunch();


	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	/** G-220: the key of the panel shows only on the panel, not on every beam of the site */
	bool IsConsole(const UPrimitiveComponent* Part) const;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	/** The lowest number that is not on yet; NAME_None once the rocket is complete */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FName GetNextPartId() const;

	/** F5-04: the part is ordered, delivered or already on the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOwnedOrInstalled(FName PartId) const;

	/** G-217: the part was delivered and is not on yet */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPartReady(FName PartId) const;

	/** G-217: the part is paid for and comes with a helicopter */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOrdered(FName PartId) const;

	/** F6-02: server; the rocket and the chairs as the save left them */
	void ApplyLoadedRocket(int32 InPartsMask, const TArray<FRYSavedChair>& InChairs);
	TArray<FRYSavedChair> SaveChairs() const;
	/** G-175 / G-219: the parts that hang in their places, as far as they are fitted, and GetFitLook; after ApplyLoadedRocket */
	void SaveWork(TArray<FRYSavedFit>& OutFits, int32& OutLook) const;
	void ApplyLoadedWork(const TArray<FRYSavedFit>& InFits, int32 InLook);

	/** G-16 server (admin panel): the rocket is finished at once, with a chair for everyone tied down.
	 *  False if the rocket is already finished or has launched */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	bool AdminCompleteRocket();

	// ---- DT_RocketParts; the numbers run from 1 to PartCount ----

	/** The row of a part; null if it is not a rocket part */
	static const FRocketPartRow* FindPart(FName PartId);
	/** 0 if it is not a rocket part */
	static int32 GetPartNumber(FName PartId);
	static FName GetPartAt(int32 Number);
	static FString GetPartLabel(FName PartId);
	/** The table's price, and what this team pays for it (G-172: by its size) */
	static int32 GetPartCost(FName PartId);
	static int32 GetPartPrice(const UObject* WorldContextObject, FName PartId);
	/** G-173, every machine: lamps, steam and hissing valves before the rocket goes. Off: the steam ends; the lamps go out unless it has left.
	 *  Cheap to call again and again with the same value */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void SwitchPrelaunch(bool bOn);

	/** Pictures without a game (Tools/UE5): the first Count parts are on */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_ShowParts(int32 Count);

protected:
	UFUNCTION()
	void OnRep_PartsMask(int32 OldValue);

	/** Every machine: shows the parts that are on, with their collision */
	void ShowParts();
	/** Server: PartsMask and everything that follows from it, here and in the island state */
	void SetPartsMask(int32 Mask);
	/** Every machine: the places where parts go on */
	void RefreshFitSpots();

	void ShowMatchResults();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ConsoleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> ConsoleLight;

	// ---- the rocket (the models stand in its own coordinates: z 0 = top of the pad, the door looks along +Y)

	/** What flies */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<USceneComponent> RocketRoot;
	/** What stays: the same place, but it never moves */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<USceneComponent> PadRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> PadMesh;
	/** Frame and floor, there from the first day */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> SkeletonMeshes;
	/** Part 1..12 at index 0..11 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> PartMeshes;
	/** G-173: the small things on each part (pumps, pipes, rivets, the cabin's instruments), index like PartMeshes, no collision */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> PartDetails;
	/** Comes with part 6; shuts for the launch */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> DoorLeaf;
	/** Come with part 11: the helm's lamps and screen, a bulb for the room */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> HelmGlow;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UPointLightComponent> CabinLight;
	/** Comes with part 12, stays on the pad */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> Igniter;
	/** The step over the sill of the door. The map keeps the ladder of before under the names Ladder_n: new names, or they load as null */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UBoxComponent> SillStep;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> WorkLamps;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<USpotLightComponent>> WorkLights;

	// ---- G-216: the scaffold (RocketScaffold.cpp); it stays on the ground
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Scaffold") TObjectPtr<UStaticMeshComponent> ScaffoldMesh;
	/** Decks, stairs and rails to walk on and lean at: the model itself has no collision */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Scaffold") TArray<TObjectPtr<UBoxComponent>> ScaffoldBoxes;
	/** The planks from the decks to the rocket, each with its boxes */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Scaffold") TArray<TObjectPtr<UStaticMeshComponent>> ScaffoldFlaps;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Scaffold") TArray<TObjectPtr<UBoxComponent>> FlapBoxes;
	void BuildScaffold();
	/** They fold up together with the door that shuts */
	void UpdateFlaps(float DeltaSeconds);
	/** In the way of the launch: on the pad, on the scaffold or its stairs (rocket space) */
	static bool IsOnScaffold(const FVector& Local);
	float FlapUp = 0.f;

	void BuildRocket();
	void UpdateDoor(float DeltaSeconds);
	float DoorYaw = 0.f;

	// ---- G-173: the flight

	/** The server's clock (AGameStateBase::GetServerWorldTimeSeconds) when the motors were lit; below 0: not yet */
	UPROPERTY(Replicated)
	double LaunchedAt = -1.0;
	/** This machine's own: it runs on smoothly and is drawn towards the server's */
	double FlightSeconds = -1.0;
	FRYFlightState Flight;
	bool bRocketGone = false;
	void TickFlight(float DeltaSeconds);
	void BeginFlight();
	/** DT_RocketFlight stays loaded while there is a site */
	UPROPERTY(Transient)
	TObjectPtr<const UObject> FlightTable;
	/** Server: who has seen the end screen */
	TSet<TWeakObjectPtr<const APC_PrisonerController>> ToldResults;

	/** The [E] spot of the red button; every machine has its own */
	UPROPERTY(Transient)
	TObjectPtr<ARocketLaunchButton> LaunchButton;

	FVector GetOutsideSpot() const;

	/** Server: spawns a chair; Slot -1 = loose, beside the rocket */
	ARocketChair* SpawnChair(int32 Look, int32 Slot);

	/** Server: when each player last used a chair or the button */
	TMap<TWeakObjectPtr<const APlayerState>, double> LastUse;

	FTimerHandle ResultTimerHandle;

	/** This machine's player is near and not the one who works */
	bool ShowsWorkHere() const;

	// ---- G-217 / G-218: server

	void SpawnFitSpots();
	/** The pallet that lies there now or is on its way */
	UPROPERTY(Transient) TObjectPtr<ARocketDelivery> Delivery;
	void SpawnCargo(int32 Number);
	/** A load of a part that is on already, or hangs, is no longer needed */
	void RemoveCargo(int32 Number);
	void SpawnDelivery(const TArray<uint8>& Numbers, bool bLiesThere);

	// ---- G-160 (RocketCrew.cpp)

	UPROPERTY(Transient, ReplicatedUsing = OnRep_Hush)
	FRocketHushState Hush;
	UFUNCTION()
	void OnRep_Hush(const FRocketHushState& Old);

	double ServerNow() const;

	// server
	void ServerTickHush(float DeltaSeconds);
	/** The one who makes a noise right now, or null */
	ACH_Prisoner* FindLoudest(const TArray<ACH_Prisoner*>& InSilo, const FRocketCrewRow& Set) const;
	void PublishHush();
	/** By this machine's clock (FPlatformTime), like the steps of the work */
	double ListenStart = 0.0;
	FRYHushLogic HushLogic;

	// every machine
	void UpdateHushView(float DeltaSeconds);
	/** GetFitLook */
	UPROPERTY(Transient, ReplicatedUsing = OnRep_TaskLook)
	uint8 TaskLook = 0;
	/** G-175, server: it came with the save */
	bool bLookLoaded = false;
	UFUNCTION()
	void OnRep_TaskLook() { RefreshFitSpots(); }
	/** The show before the launch: each machine has its own */
	UPROPERTY(Transient)
	TObjectPtr<ARocketPrelaunchFX> PrelaunchFX;

	UPROPERTY(Transient)
	TObjectPtr<ARocketHushShow> HushShow;
	/** DT_RocketCrew stays loaded while there is a site (FRocketCrewRow::Get) */
	UPROPERTY(Transient)
	TObjectPtr<const UObject> CrewTable;
	float DimTimer = 0.f;
};
