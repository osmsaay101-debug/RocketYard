// Rocket Yard - G-109: what every game table of the dorm shares (cards: PistiTable, tiles: OkeyTable): four stools round it, sitting down with
// [F] and getting up again, who sits where, and the clock that keeps anybody from holding the others up. The games themselves are in the tables.
// G-128: they stand in the yard, tea and ashtrays on them. Whoever sits there sees the whole table and what he holds in one view that never
// moves: the mouse moves a pointer over it.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileStation.h"
#include "SeatedGameTable.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class UAnimSequence;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
enum class ERYSeatPose : uint8;

UCLASS(Abstract)
class ROCKETYARD_API ASeatedGameTable : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ASeatedGameTable();

	static constexpr int32 NumSeats = 4;

	/** The table whose stool the prisoner sits on (null: none) */
	static ASeatedGameTable* SatOn(const ACH_Prisoner* Prisoner);
	/** The table seen from a stool: x away from the player, y to his right */
	static FTransform SeatFrame(int32 Seat);
	/** Seated: where the eyes are, from the stool's place on the floor, how far down they look and how wide they see (16:9). It stays like that. */
	const FVector& GetSeatEye() const { return SeatEye; }
	float GetSeatViewPitch() const { return SeatViewPitch; }
	float GetSeatFov() const { return SeatFov; }
	int32 SeatOf(const ACH_Prisoner* Prisoner) const;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Ride; }

	// IRYTactileStation
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual bool TactilePointer(FVector& OutAt) const override;
	virtual ERYStationScreen TactileScreen() const override { return LocalSeat != INDEX_NONE ? ERYStationScreen::Nothing : ERYStationScreen::Whole; }
	virtual float TactileRange() const override { return 260.f; }

protected:
	/** Time for one move; who let it run out gets the short one until he plays himself again */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "3.0"))
	float TurnSeconds = 25.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "1.0"))
	float AwayTurnSeconds = 5.f;

	/** G-139: how fast the pointer is, as degrees of view for one unit of the mouse (the view itself turns 2.5). 1.0 is about the pointer of Windows;
	 *  the player's own mouse setting comes on top */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "0.1"))
	float PointerSpeed = 1.f;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TArray<TObjectPtr<UStaticMeshComponent>> Stools;

	/** Only for looking at a stool: nothing bumps into it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TArray<TObjectPtr<UBoxComponent>> StoolBoxes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TArray<TObjectPtr<USceneComponent>> SeatPoints;

	/** On the table, only to look at: a glass of tea for every stool, two ashtrays, and what rises from them */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TObjectPtr<UInstancedStaticMeshComponent> Teas;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TObjectPtr<UInstancedStaticMeshComponent> Ashtrays;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|GameTable")
	TObjectPtr<UInstancedStaticMeshComponent> Wisps;

	UPROPERTY(ReplicatedUsing = OnRep_Sitters)
	TObjectPtr<ACH_Prisoner> Sitters[4]; // NumSeats: the header tool wants the number

	UFUNCTION() void OnRep_Sitters();

	// ---- the measures of SM_Yard_Table; a table with others sets them in its constructor
	/** The cloth */
	static constexpr float ClothHeight = 58.f;
	/** From the middle of the table to a stool: somebody sits on it / it is pushed under the table */
	float StoolOut = 71.f;
	float StoolIn = 52.f;
	/** The view that holds the whole table and the own hand or rack */
	FVector SeatEye = FVector(4.f, 0.f, 124.f);
	float SeatViewPitch = -52.f;
	float SeatFov = 74.f;
	/** The panel stays beside the far half of the table: what lies near him on the right is his own */
	static constexpr float PanelHeight = 0.36f;
	/** In a corner on the right of every stool (as SeatFrame), clear of all that is played */
	FVector2D TeaSpot = FVector2D(-40.4f, 40.4f);
	FVector2D AshtraySpot = FVector2D(-29.4f, 40.7f);
	ERYSeatPose SeatPose;
	/** "Kart Masasına Otur" */
	const TCHAR* SitWords = TEXT("Otur");

	/** Constructor: the table, the four stools, where one sits and what stands on the table, after the measures are set. Cloth: null for the mesh's own */
	void CreateTable(const TCHAR* Cloth = nullptr);
	/** Puts the tea and the ashtrays where they belong */
	void LayTheTable();

	// ---- what the game says and hears (server)
	/** A game is running: nobody can sit down */
	virtual bool IsGameOn() const { return false; }
	/** Somebody has sat down: other players round the table */
	virtual void SeatTaken(int32 Seat) {}
	/** Somebody is gone (already out of Sitters). Without him the game that he was in cannot go on. */
	virtual void SeatLeft(int32 Seat, const FString& Name) {}

	// ---- server
	bool SitDown(ACH_Prisoner* Prisoner, APC_PrisonerController* Player);
	/** Frees the stool */
	void Leave(int32 Seat);
	void StandUp(ACH_Prisoner* Prisoner, int32 Seat) const;
	/** Whoever is no longer really there (gone, knocked out, carried off) is taken off his stool */
	void VacateLost();
	void Tell(int32 Seat, const FString& Message) const;
	void TellAll(const FString& Message) const;
	/** The seat of a player who may speak for himself here (none: INDEX_NONE) */
	int32 SeatOfPlayer(const APC_PrisonerController* PC) const;
	/** Sends one player what only he may know */
	void SendPrivate(int32 Seat, const TArray<uint8>& Private) const;
	/** Real random bits: from a seeded stream a cheater could work out everything from what he holds himself */
	static uint32 RandomBits();

	// ---- every machine
	float ServerNow() const;
	int32 NumSeated() const;
	static FString SitterName(const ACH_Prisoner* Prisoner);
	/** What the local player's panel calls somebody */
	FString NameFor(int32 Seat, int32 Me) const;
	/** True while one still moves */
	bool UpdateStools(float DeltaSeconds, bool bAtOnce);
	void WakeUp();
	void PlaySoundAt(USoundBase* Sound, const FVector& Local, float Volume) const;
	/** What the others see of him when he puts something on the table */
	static void PlayClip(ACH_Prisoner* Prisoner, UAnimSequence* Clip);
	static USoundBase* OneOf(const TArray<TObjectPtr<USoundBase>>& From);
	ACH_Prisoner* LocalPlayer() const { return LocalSitter.Get(); }
	/** The clock on the panel of a player */
	static FRYTactileHudMeter ClockMeter(float Left, float Whole);
	/** The same small disorder on every machine: -1..1 */
	static float Messy(int32 Seed, int32 Salt);

	template <typename T>
	static T* LoadQuiet(const TCHAR* Path)
	{
		return LoadObject<T>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	static void AddSound(TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path);

	TWeakObjectPtr<APC_PrisonerController> SeatPlayer[NumSeats];
	bool bAway[NumSeats] = { false, false, false, false };
	FTimerHandle TurnTimer;
	FTimerHandle WatchTimer;

	// ---- the local player's own view
	TWeakObjectPtr<ACH_Prisoner> LocalSitter;
	int32 LocalSeat = INDEX_NONE;
	/** Where the mouse has moved the pointer: to the right and up, one before the eye */
	FVector2D Pointer = FVector2D::ZeroVector;
	/** He came to the table seeing himself from behind, and gets that view back */
	bool bWasThirdPerson = false;
	/** What the pointer points at, as if he looked there */
	FRYTactileAim PointerAim() const;
	/** Moves the pointer onto a point of the world, as the mouse would */
	void PointAt(const FVector& World);
};
