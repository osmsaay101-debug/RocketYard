// Rocket Yard - G-323, G-333: an instrument a prisoner plays by hand: the bağlama of the dorm (taken with [E], played standing where he is)
// and the piano of the casino ship (he sits down at it with [F]). One way of playing for both: while he plays, the letter keys are the
// notes (two rows like a keyboard: Z X C V B N M and Q W E R T Y U I O P, the keys above each row the sharps), [F] or [Esc] ends it.
// The player hears his own note at once; everybody else gets it from the server.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "InputCoreTypes.h"
#include "Tactile/RYTactileStation.h"
#include "Instrument.generated.h"

class ACH_Prisoner;
class APlayerController;
class UBoxComponent;
class UCOMP_BoatVoyage;
class UInstancedStaticMeshComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
struct FRYShipFitRow;

UENUM(BlueprintType, meta = (ScriptName = "RYInstrumentKind"))
enum class ERYInstrument : uint8
{
	Baglama,
	Piano
};

/**
 * Made by the server. Who plays is Player (replicated); a note is the player's key, checked by the server (who: the one who has the
 * session; how far: the session's own range check; how often: the session's input budget) and told to everybody, unreliably.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARYInstrument : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARYInstrument();

	/** How many semitones the keys reach from the lowest one */
	static constexpr int32 NumNotes = 29;

	/** Server: the bağlama of the dorm, leaning where the cell decoration had it */
	static void SpawnBaglama(UWorld* World);
	/** Server: the piano of a ship whose row of DT_ShipFits has one */
	static void SpawnPiano(AActor* Ship, FName Fit);
	/** The piano he sits at (null: none) */
	static ARYInstrument* SatOn(const ACH_Prisoner* Prisoner);
	/** The instrument he plays right now (null: none) */
	static ARYInstrument* PlayedBy(const ACH_Prisoner* Prisoner);
	/** Where the eyes of who sits at the piano are, from the seat point */
	static FVector GetSeatEye();
	/** His own machine, before any binding sees the key (URYPlayerInput): true = he plays and the key was a note, the end, or nothing */
	static bool HandleKey(const APlayerController* PC, const FKey& Key, EInputEvent Event);

	ERYInstrument GetKind() const { return Kind; }
	ACH_Prisoner* GetPlayer() const { return Player; }

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override;

	// IRYTactileStation
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual float TactileRange() const override { return 260.f; }
	virtual FVector TactileAnchor() const override;
	virtual bool TactileLocksMovement() const override { return true; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: plays that note as the player's key would (his own machine) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Play(int32 Note) { LocalPlay(Note); }
	/** Tests: how many notes this machine has heard or played here */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetNotesHeard() const { return NotesHeard; }

	// ---- settings
	/** The MIDI number of the lowest key of the bağlama; the recordings go from 43 to 64, so no key is more than four half tones away from one */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	int32 BaglamaFirstNote = 40;
	/** The lowest key of the keyboard on the piano, as a MIDI number; it is moved onto the piano's own keys */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	int32 PianoFirstNote = 48;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument", meta = (ClampMin = "0.0"))
	float Volume = 1.f;
	/** A piano key stays down this long (s) and goes this deep (degrees) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument", meta = (ClampMin = "0.05"))
	float KeyDownSeconds = 0.16f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	float KeyDownDegrees = 3.5f;

	/** In his own view, from the eyes: where the bowl lies, where the neck goes, where the strings look; and how far from the bowl's end the two hands lie (cm) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewAt = FVector(40.0, 17.0, -31.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewNeck = FVector(0.22, -0.82, 0.42);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewFace = FVector(-0.45, 0.0, 0.9);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector NeckHand = FVector(0.0, 0.0, 70.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector StringHand = FVector(7.0, 0.0, 24.0);
	/** The hands over the piano's keys, from the key that was struck last: towards him, up (cm) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector2D KeyHand = FVector2D(14.0, 4.0);
	/** Turns the left hand over the keys in its own space (the right one is its mirror) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FRotator KeyHandTurn = FRotator(0.0, 0.0, 0.0);

private:
	/** His own hands: at the neck and the strings, over the keys */
	void ShowHands(float DeltaSeconds);
	/** The key each hand lies over, eased */
	double HandKey[2] = { 7.0, 19.0 };
	int32 HandNote[2] = { 7, 19 };
	float HandDown[2] = { 0.f, 0.f };

	UPROPERTY(ReplicatedUsing = OnRep_Kind)
	ERYInstrument Kind = ERYInstrument::Baglama;

	/** The piano's ship and its row of DT_ShipFits */
	UPROPERTY(Replicated)
	TObjectPtr<AActor> Ship;
	UPROPERTY(Replicated)
	FName FitName;

	UPROPERTY(ReplicatedUsing = OnRep_Player)
	TObjectPtr<ACH_Prisoner> Player;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<USceneComponent> Root;
	/** The bağlama itself: at home on Root, in the player's arms while he plays */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<UStaticMeshComponent> Body;
	/** What the look hits */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<UBoxComponent> UseBox;
	/** The piano stool: the floor below who sits there */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<USceneComponent> SeatPoint;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<UInstancedStaticMeshComponent> WhiteKeys;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<UInstancedStaticMeshComponent> BlackKeys;

	UPROPERTY()
	TObjectPtr<USoundAttenuation> Reach;
	UPROPERTY()
	TObjectPtr<UStaticMesh> BaglamaMesh;
	/** One recording every third semitone; the notes between are the nearest one, tuned */
	UPROPERTY()
	TMap<int32, TObjectPtr<USoundBase>> Samples;

	UFUNCTION()
	void OnRep_Kind();
	UFUNCTION()
	void OnRep_Player();

	/** Server, to everybody: that note sounded. Unreliable: a lost one is a note nobody misses */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Note(uint8 Note);

	void Dress();
	/** The piano, every machine, until its ship has said which one it is */
	bool GoAboard();
	void LoadSamples(const TCHAR* Name, int32 From, int32 To);
	int32 FirstNote() const;
	/** Sound and what is seen of it, on this machine */
	void Sound(int32 Note);
	/** His own machine: the note at once, and the request to the server */
	void LocalPlay(int32 Note);
	/** Where the bağlama hangs right now */
	void PlaceBody();
	void Free(ACH_Prisoner* Prisoner);

	const FRYShipFitRow* Fit = nullptr;
	UPROPERTY(Transient)
	TObjectPtr<UCOMP_BoatVoyage> Voyage;
	/** Piano: instance and colour of each key (by key of the model), and when it went down */
	struct FKeyShown
	{
		bool bBlack = false;
		int32 Instance = 0;
		FTransform Up;
		double DownAt = -100.0;
		bool bDown = false;
	};
	TArray<FKeyShown> KeysShown;
	/** The strum: the bağlama nods after a note */
	float Strum = 0.f;
	int32 NotesHeard = 0;
	double NextGesture = 0.0;
	TWeakObjectPtr<ACH_Prisoner> BodyOn;
};
