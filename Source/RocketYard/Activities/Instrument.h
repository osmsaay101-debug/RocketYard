// Rocket Yard - G-323, G-333: an instrument a prisoner plays by hand: the bağlama of the dorm (taken with [E]) and the piano of the
// casino ship (he sits down at it with [F]). One way of playing for both: while he has it, the number keys are the notes: 1 .. 8 are
// Do Re Mi Fa Sol La Si Do (G-353). [F] or [Esc] gets him up from the piano.
// G-358: with the bağlama in his arms he walks about and opens doors; [Q] lays it down where he looks, or leans it against the wall there.
// The player hears his own note at once; everybody else gets it from the server.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "InputCoreTypes.h"
#include "Player/RYHandRig.h"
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

/** G-358: where the bağlama lies while nobody has it */
USTRUCT()
struct FRYRestPlace
{
	GENERATED_BODY()

	UPROPERTY()
	FVector At = FVector::ZeroVector;
	UPROPERTY()
	FRotator Turn = FRotator::ZeroRotator;
	/** False: still where it was made */
	UPROPERTY()
	bool bSet = false;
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

	/** Do Re Mi Fa Sol La Si Do, and how many half tones the last one is over the first */
	static constexpr int32 NumNotes = 8;
	static constexpr int32 Octave = 12;

	/** Server: the bağlama of the dorm, leaning where the cell decoration had it */
	static void SpawnBaglama(UWorld* World);
	/** Server: the piano of a ship whose row of DT_ShipFits has one */
	static void SpawnPiano(AActor* Ship, FName Fit);
	/** The piano he sits at (null: none) */
	static ARYInstrument* SatOn(const ACH_Prisoner* Prisoner);
	/** The instrument he plays right now (null: none) */
	static ARYInstrument* PlayedBy(const ACH_Prisoner* Prisoner);
	/** G-358: the bağlama is in his arms: he walks, but his hands take nothing else */
	static bool InArms(const ACH_Prisoner* Prisoner);
	/** Where the eyes of who sits at the piano are, from the seat point */
	static FVector GetSeatEye();
	/** His own machine, before any binding sees the key (URYPlayerInput): true = he plays and the key was a note, the end, or nothing */
	static bool HandleKey(const APlayerController* PC, const FKey& Key, EInputEvent Event);

	ERYInstrument GetKind() const { return Kind; }
	ACH_Prisoner* GetPlayer() const { return Player; }
	/** G-353: where his two hands lie on it right now, in the axes of Space: his own view (bOwnView, Space = the camera) or the body the others see. false: not yet */
	bool FillHands(const FTransform& Space, bool bOwnView, FRYHandAt (&Out)[2]) const;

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
	virtual bool TactileLocksMovement() const override { return Kind == ERYInstrument::Piano; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: plays that note as the player's key would (his own machine) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Play(int32 Note) { LocalPlay(Note); }
	/** Tests: how many notes this machine has heard or played here */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	int32 GetNotesHeard() const { return NotesHeard; }

	// ---- settings
	/** The MIDI number of the bağlama's lower Do; every note from 43 to 64 is recorded */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	int32 BaglamaFirstNote = 48;
	/** The lower Do on the piano, as a MIDI number; it is moved onto the piano's own keys */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	int32 PianoFirstNote = 60;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument", meta = (ClampMin = "0.0"))
	float Volume = 1.f;
	/** A piano key stays down this long (s) and goes this deep (degrees) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument", meta = (ClampMin = "0.05"))
	float KeyDownSeconds = 0.16f;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Instrument")
	float KeyDownDegrees = 3.5f;

	/** The bağlama in his own view, from the eyes: where the bowl's end lies, where the neck goes, where the strings look (cm). They look away from him, as in his arms (G-358) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewAt = FVector(50.0, 36.0, -46.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewNeck = FVector(0.1, -0.94, 0.3);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ViewFace = FVector(1.0, 0.0, 0.1);
	/** The same as the others see it, from the middle of his body: the bowl before the right half of his belly, the neck to the left and a little up */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ArmsAt = FVector(16.0, 32.0, -3.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ArmsNeck = FVector(0.04, -0.93, 0.38);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector ArmsFace = FVector(1.0, 0.0, 0.05);
	/** Where the right hand strikes: above the bowl's end, off the strings (cm); how far it goes across them; which way its thumb leans to the neck */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector2D StrikeAt = FVector2D(25.0, 2.6);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	double StrikeAcross = 3.2;
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	double StrikeLean = 1.0;
	/** So far down he looks when he sits down at the piano: at the keys (degrees) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	double PianoLook = -50.0;
	/** A finger stays down this long after its note (s) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	float FingerDownSeconds = 0.55f;
	/** The hands over the piano's keys, from the key that was struck last: towards him, up (cm) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FVector2D KeyHand = FVector2D(14.0, 4.0);
	/** Turns the left hand over the keys in its own space (the right one is its mirror) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Instrument")
	FRotator KeyHandTurn = FRotator(0.0, 0.0, 0.0);

private:
	/** Every machine: the hands go to the note that was played last */
	void MoveHands(float DeltaSeconds);
	/** Where the bağlama is, from his eyes or from the middle of his body */
	FTransform HeldAt(bool bOwnView) const;
	/** The same in the space of his mesh, and it goes along with his chest: he walks, leans and ducks with it (G-358) */
	FTransform HeldInMesh() const;
	/** What his chest has moved from its place in the rest pose (space of the mesh), eased */
	FTransform Lean = FTransform::Identity;
	/** Own view: the steps, seen in it (cm) */
	FVector Sway = FVector::ZeroVector;
	double StepPhase = 0.0;
	void FollowBody(float DeltaSeconds);

	// ---- G-358, server: it stays where he puts it
	/** Puts it down for him: where he looks (bWish), before his feet, where he last stood; in no place at all, where it came from */
	void PutDown(const ACH_Prisoner* Who, bool bWish);
	/** Flat on its back on this ground, the strings up, whichever way it fits; bUnderHim: even between his feet */
	bool LayAt(const FVector& Ground, double LookYaw, const AActor* Who, bool bUnderHim = false);
	/** Upright against this wall */
	bool LeanAt(const FHitResult& Wall, const AActor* Who);
	bool Rest(const FTransform& At, class UPrimitiveComponent* On, const AActor* Who);
	bool GroundBelow(const FVector& From, double Down, const AActor* Who, FHitResult& Out) const;
	/** What it lies on has gone (a ship sailed, a cart drove off): down to the ground, or home */
	void CheckRest();
	FTransform Home;
	FVector LastFeet = FVector::ZeroVector;
	bool bStood = false;
	TWeakObjectPtr<class UPrimitiveComponent> RestsOn;
	FVector RestsOnAt = FVector::ZeroVector;
	float RestTimer = 0.f;
	UPROPERTY(ReplicatedUsing = OnRep_Resting)
	FRYRestPlace Resting;
	UFUNCTION()
	void OnRep_Resting();

	int32 LastNote = 0;
	double LastNoteAt = -100.0;
	/** Bağlama, eased: how far along the neck the left hand is and across which string, on which side of the strings the right one */
	double NeckAt = 0.0;
	double StringAt = 0.0;
	double StrikeSide = 1.0;
	double StrikeWants = 1.0;
	/** Piano: the key each hand lies over (half tones over the lower Do), eased, and how deep it presses */
	double HandKey[2] = { 0.0, 12.0 };
	float HandDown[2] = { 0.f, 0.f };
	/** The hands of the prisoners' body, for the length of the fingers */
	FRYHandRig Hands;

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
	/** G-356: the bağlama in his own view, low at the edge of the screen. No mirror shows it: there, as for the others, the Body in his arms is seen */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Instrument")
	TObjectPtr<UStaticMeshComponent> InView;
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
	/** The recordings; a note without one is the nearest one, tuned */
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
	int32 NotesHeard = 0;
	TWeakObjectPtr<ACH_Prisoner> BodyOn;
	bool bBodyInView = false;
};
