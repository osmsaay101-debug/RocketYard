// Rocket Yard - G-324: the dart board of the dorm. [E] before it takes a dart into the hand: he aims with his look, holds the left
// button to draw his arm back and lets go to throw. Up to four play in turn, three darts each, from 301 down to exactly nothing.
// The darts stay in the board until the next one pulls them out; who has how much left stands on the slate beside the board.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileStation.h"
#include "DartBoard.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;

/** One who plays */
USTRUCT()
struct FRYDartPlayer
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<ACH_Prisoner> Who;
	UPROPERTY()
	FString Name;
	UPROPERTY()
	int32 Left = 0;
};

/** A dart that sticks: where on the face from the bull, as the thrower sees it (cm) */
USTRUCT()
struct FRYDartStuck
{
	GENERATED_BODY()

	UPROPERTY()
	FVector2D At = FVector2D::ZeroVector;
	UPROPERTY()
	uint8 Player = 0;
};

/**
 * Made by the server where the cell's decoration had the board. Everything is the server's: whose turn it is, where a dart
 * sticks (its own view of the thrower and its own clock for the draw) and what it is worth (RYDart::Score).
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ADartBoard : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ADartBoard();

	static constexpr int32 MaxPlayers = 4;
	static constexpr int32 DartsATurn = 3;

	/** Server: the board of the dorm */
	static void SpawnAll(UWorld* World);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override;

	// IRYTactileStation
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return 460.f; }
	virtual FVector TactileAnchor() const override;
	virtual bool TactileLocksMovement() const override { return false; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: "Ali 301 | Veli 260", whose turn (-1: nobody plays) and how many darts stick */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString GetScoreText() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetTurn() const { return Players.Num() > 0 ? Turn : -1; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetNumDarts() const { return Darts.Num(); }
	/** Tests, server: his dart sticks there (cm from the bull, right and up) as if he had thrown it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Stick(ACH_Prisoner* Prisoner, float Right, float Up);

	// ---- settings
	/** Everybody begins with this */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "1"))
	int32 StartPoints = 301;
	/** How much bigger than a real board the model is */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "0.2"))
	float BoardScale = 1.f;
	/** Nearer to the board than this nobody throws (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "50.0"))
	float ThrowLine = 190.f;
	/** The arm is drawn back fully after this long (s); held longer it begins to tremble */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "0.2"))
	float DrawSeconds = 1.1f;
	/** The draw that carries the dart exactly where he looks (0..1), and how far off it goes up or down for a whole draw too much or too little (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float GoodDraw = 0.7f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart")
	float DrawSpreadCm = 26.f;
	/** A draw this near the good one costs nothing */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart")
	float DrawSlack = 0.08f;
	/** What the hand itself adds, even with a perfect draw (cm, one sigma) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "0.0"))
	float HandSpreadCm = 0.9f;
	/** The dart is in the air this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Dart", meta = (ClampMin = "0.05"))
	float FlightSeconds = 0.24f;

	/** The dart between his fingers, in his own view: its point from the eyes, which way it lies (+X goes from the point to the flights) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Dart")
	FVector HandAt = FVector(44.0, 7.0, -10.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Dart")
	FRotator HandTurn = FRotator(-6.0, 172.0, 45.0);
	/** How the fingers lie on it: the turn of the hand round the dart, and how far behind the point they hold it (cm) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Dart")
	FRotator FingerTurn = FRotator(0.0, 235.0, 0.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Dart")
	float FingersBehind = 5.f;
	/** How far the drawn arm takes it back (cm) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Dart")
	float DrawBack = 9.f;

private:
	/** The dart and the fingers in his own view */
	void ShowHand();
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UStaticMeshComponent> InHand;

	UPROPERTY(ReplicatedUsing = OnRep_Game)
	TArray<FRYDartPlayer> Players;
	UPROPERTY(ReplicatedUsing = OnRep_Game)
	int32 Turn = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Game)
	int32 Thrown = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Game)
	TArray<FRYDartStuck> Darts;
	/** What happened last: "Ali: Üçlü 20 (60)" */
	UPROPERTY(ReplicatedUsing = OnRep_Game)
	FString LastLine;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UStaticMeshComponent> Board;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UBoxComponent> UseBox;
	/** The chalk line on the floor */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UStaticMeshComponent> Line;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UTextRenderComponent> Slate;
	/** The darts in the board, and the one in the air */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TArray<TObjectPtr<UStaticMeshComponent>> Stuck;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Dart")
	TObjectPtr<UStaticMeshComponent> Flying;
	UPROPERTY()
	TObjectPtr<UStaticMesh> DartMesh;

	UFUNCTION()
	void OnRep_Game();

	/** Server, to everybody: a dart left his hand at From and flies to that place of the face. Unreliable: the dart that sticks comes by itself */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Throw(FVector_NetQuantize From, FVector2D To);

	int32 IndexOf(const ACH_Prisoner* Prisoner) const;
	void Leave(ACH_Prisoner* Prisoner);
	void NextTurn();
	/** Server: the dart has arrived */
	void Land(ACH_Prisoner* Prisoner, const FVector2D& At);
	/** The place on the face in the world: Right and Up as the thrower sees them */
	FVector OnFace(const FVector2D& At, float Out = 0.f) const;
	FTransform DartPose(const FVector2D& At) const;
	void Refresh();

	// ---- server
	bool bInAir = false;
	int32 TurnBegan = 0;
	double NextTooNear = 0.0;
	FTimerHandle LandTimer;
	FTimerHandle PullTimer;

	// ---- this machine
	double FlyBegan = -100.0;
	FVector FlyFrom = FVector::ZeroVector;
	FVector2D FlyTo = FVector2D::ZeroVector;
	/** His own machine: when the button went down (< 0: it is up) */
	double LocalDrawBegan = -1.0;
};
