#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Core/RocketYardTypes.h"
#include "Core/RYAvatarTypes.h"
#include "Core/RY_PersistTypes.h"
#include "WorkStations/SeaCatch.h"
#include "RYTestLibrary.generated.h"

class APrisonMiniGameActor;

/**
 * Helpers for the automated PIE tests in Tools/Tests (not used by gameplay).
 * Anything a Python test calls runs inside the editor's script guard, where Client RPCs run locally
 * on the server instead of being sent. CallLater runs the call on a later world tick, outside that
 * guard, so the test exercises the same network path as real input. Does nothing in Shipping builds.
 */
class UButton;
class UUserWidget;
class UWidget;
class APC_PrisonerController;
class APlayerController;
class ACH_Prisoner;
class UCOMP_PrisonerInteraction;

/**
 * G-167: one moment of a prisoner's own view, for pictures and measurements (URYTestLibrary::OwnViewForTest).
 * Places are relative to the eye: x forward, y right, z up (cm); a held thing's +Z is its axis.
 */
USTRUCT(BlueprintType)
struct FRYOwnViewCase
{
	GENERATED_BODY()

	/** Where he looks, and how fast he turns his head (degrees a second) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FRotator Look = FRotator::ZeroRotator;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FRotator Turning = FRotator::ZeroRotator;
	/** cm/s on the ground. Falling other than 0: he is in the air and goes up or down as fast as this */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") float Speed = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") float Falling = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") bool bSwims = false;
	/** The belt's slot; 0 = nothing in the hand. bSwing: a blow begins with the first step. bCharge: the rod is drawn back */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") int32 ToolSlot = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") bool bSwing = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") bool bCharge = false;
	/** A name of ERYHandGesture: begins with the first step, towards At; Side as in PlayGesture */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FName Gesture;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FVector At = FVector(90.0, 5.0, -15.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") int32 Side = -1;
	/** What the hands hold all the time: Between, Fist, Small or Cards, as the functions of URYFirstPersonHands say it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FName Holds;
	/** Held: Small: in the right hand, with this pose (a name of ERYHandPose; none = this hand is empty); HeldLeft: in the left one */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FTransform Held;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FTransform HeldLeft;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FName Pose;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FName PoseLeft;
	/** Half the size of what is held; the measurements take it for a Box, a Ball or a Rod (along +Z) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FVector HalfSize = FVector(10.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FName Solid = FName(TEXT("Box"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") float Size = 1.f;
	/** Cards: where the shoulder is, and how far up the fingers hold them */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") FVector Shoulder = FVector(-8.0, -20.0, -34.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Test") float CardsUp = 8.f;
};

UCLASS()
class ROCKETYARD_API URYTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Runs "FunctionName Arg1 Arg2 ..." on Target after DelaySeconds (0 = next tick). Object arguments are full path names. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void CallLater(UObject* Target, const FString& Command, float DelaySeconds = 0.f);

	/** G-94, next tick: the use key as the server gets it, [E] or [F], whichever the thing before the prisoner wants */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressUseKey(UCOMP_PrisonerInteraction* Hands);

	/** Moves Target to Location (no sweep, so overlaps fire) after DelaySeconds (0 = next tick) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void MoveLater(AActor* Target, FVector Location, float DelaySeconds = 0.f);

	/** G-168, next tick: Player presses and lets go of a key; it goes the way of the real one, through his input bindings */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressGameKey(APlayerController* Player, FName KeyName);

	/** On the next tick, gives Target a key press as if it had keyboard focus (runs its own key handler).
	 *  A real key press through Slate is not used: in PIE the editor takes ESC to stop the session. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressKeyOn(UUserWidget* Target, FName KeyName);

	/** G-104, next tick: clicks the button. A guest's click then goes to the server as from his mouse */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void ClickLater(UButton* Button);

	/** Server, next tick: offers Player a contraband find (the choice prompt the game shows after a dig) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void OfferContrabandLater(APC_PrisonerController* Player, const FInventoryItemData& Item);

	/** Client test for a late GameState: hides the world's GameState, takes the widget off the viewport and adds it
	 *  back (so it is built while there is no GameState), then gives the GameState back after HideSeconds. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void RebuildWidgetWithLateGameState(UUserWidget* Widget, float HideSeconds = 1.f);

	/** Server, next tick: uses up the player's stamina the way repeated jumps do, until it runs out */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void ExhaustStaminaLater(ACH_Prisoner* Prisoner);

	/** Spawns an actor of Class in WorldContext's world right away (Python has no deferred spawn); null in Shipping */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static AActor* SpawnActorForTest(UObject* WorldContext, TSubclassOf<AActor> Class, FVector Location, FRotator Rotation);

	/** Server: these boats (GetBoatId; BlackMarket, Casino) are tonight's, all others leave. Their berths are set beforehand (Voyage.SetBerth). */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static void CallBoatsForTest(UObject* WorldContext, const TArray<FName>& BoatIds);

	/** Presses (true) or releases (false) the left mouse button for this locally controlled prisoner on the next tick,
	 *  through the same tool input path as the player (fishing cast/reel, swings). */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressPrimaryUseLater(ACH_Prisoner* Prisoner, bool bPressed);

	/** Next tick, outside the script guard: sends a mini game input the way the mini game screen does
	 *  (Server_MiniGameInput). From a client's own controller it goes over the network. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void SendMiniGameInputLater(APC_PrisonerController* Player, APrisonMiniGameActor* Source, int32 Value);

	/** F5-06: presses the right mouse button for this locally controlled prisoner on the next tick (tool input path) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressSecondaryUseLater(ACH_Prisoner* Prisoner);

	/** F5-06 (server): a live fish lands flopping at Location, caught by Caster, as after a good reel */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static AActor* SpawnLiveFishForTest(ACH_Prisoner* Caster, FVector Location);

	/** G-166, server: a whole fish of this kind (a row of DT_SeaCatch) into his hands; bWithGem: one that has swallowed something */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void GiveFishForTest(ACH_Prisoner* Prisoner, FName Kind, float Kg, bool bWithGem);

	/** G-166: a fish is reeled in from Hook to this angler along every way it can swim. X = the least height of the bobber above the ground,
	 *  Y = the highest it was above the water in the first tenth of the way, Z = the longest step between two neighbouring places (cm) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FVector SwimForTest(ACH_Prisoner* Angler, FVector Hook);

	/** G-166, server: a yellow boot onto his foot */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PutBootOnForTest(ACH_Prisoner* Prisoner);
	/** G-170: his voice comes in on this machine for so many seconds (there is no microphone in a test) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void SpeakForTest(ACH_Prisoner* Prisoner, float Seconds);
	/** How fast what he wears lets him walk (1 = nothing on his feet) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	static float GetJunkPaceForTest(const ACH_Prisoner* Prisoner);
	/** His own machine: the drop key, once */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressDropKeyLater(ACH_Prisoner* Prisoner);
	/** G-177, his own machine: the use key itself, once (PressUseKey goes past his machine, straight to the server) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void PressInteractLater(ACH_Prisoner* Prisoner);

	/** F7-08/F7-09: opens (bBegin) or closes a named Insights timing region, so a test can export just that stretch */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void TraceRegion(const FString& Name, bool bBegin);

	/**
	 * F7-09: the last frame's "stat unit" times in milliseconds: X game thread, Y draw (render) thread, Z RHI thread,
	 * W GPU. In a PIE session with several players these are the whole editor process (every world and window).
	 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FVector4 GetUnitTimesMs();

	/** G-74: the volume the game plays at in this world (0..1), without the UI and per-sound volumes; -1 without a sound device */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static float GetGameVolume(UObject* WorldContext);

	/** F7-08 (server): drops Item at Location the way a prisoner's drop does (replicated pickup) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static AActor* DropItemForTest(UObject* WorldContext, const FInventoryItemData& Item, FVector Location);

	/** G-77 (server): he comes back with this basket and secret stash, as from a save written before; returns what would be saved now */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FRYPrisonerRecord RestoreOldBagForTest(ACH_Prisoner* Prisoner, const TArray<FInventoryItemData>& Basket, const TArray<FInventoryItemData>& Stash);

	/** G-77: the left mouse button goes down on From and up on To (none: the corner of Target), on the next tick */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void DragOn(UUserWidget* Target, UWidget* From, UWidget* To);

	/**
	 * G-61: a real prisoner's body with something in its hands, as the others see it (for pictures). What: a row of DT_CaveOddities,
	 * "Ball" (Mesh), "Weight0".."Weight10" (G-124), "Fish", "Pick", "Axe", "Rod", "None", or "Mesh": Mesh hangs at MeshAt before him as a chair or the hopper does ("Box": carried as any actor is).
	 * Speed walks him on the spot; Pitch is where he looks. Returns the palms' distance from the thing's middle: left, right (cm, the body's forward/right/up).
	 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static TArray<FVector> PoseCarrierForTest(ACH_Prisoner* Prisoner, USkeletalMesh* Look, FName What, UStaticMesh* Mesh, FTransform MeshAt, float Seconds, float Speed = 0.f, float Pitch = 0.f);

	/**
	 * G-124, pictures in the editor: his own view with a weight of the gym in his hands (Kind 0-10, -1: none) - Charge of a throw, Curl the
	 * way through a curl - or PunchSeconds after a punch at PunchAt with one fist (0 left, 1 right). Returns where his camera is.
	 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FTransform GymOwnViewForTest(ACH_Prisoner* Prisoner, USkeletalMesh* Arms, float Pitch, int32 Kind, float Charge, float Curl, int32 PunchFist = -1, FVector PunchAt = FVector::ZeroVector, float PunchSeconds = 0.f);

	/**
	 * G-167, pictures in the editor: his own hands in this situation, Seconds further on (60 steps a second, from where the last call left them).
	 * Returns the measurements as JSON, see OwnHandsReport.
	 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FString OwnViewForTest(ACH_Prisoner* Prisoner, const FRYOwnViewCase& Case, float Seconds);

	/**
	 * G-167: the own hands as they are drawn now, as JSON. For each side: the joints in the view (cm), how far the arm is stretched, the turn of the
	 * forearm against the upper arm and of the hand against the forearm (degrees about the arm), the bend of the wrist, how far the cut end of the
	 * arm and of the sleeve is inside the picture (positive = seen; 90 and 110 degrees wide at 16:9, 90 at 4:3), and for thumb, fingers and palm the
	 * smallest distance to what is held (negative = inside it).
	 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FString OwnHandsReport(ACH_Prisoner* Prisoner, const FRYOwnViewCase& Case);

	/** G-181, pictures in the editor: he holds a wriggling fish of this kind and slaps it, Index 0 from the right, 1 from the left; the picture is Seconds
	 *  after the click (below 0: no slap). bOwnView: his own hands and view, else the body the others see. Returns the camera's place */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FTransform SlapViewForTest(ACH_Prisoner* Prisoner, ESeaCatchType Kind, int32 Index, float Seconds, bool bOwnView);

	/** G-198, pictures in the editor: this fish hangs on his back. False = it does not belong there */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static bool HangFishForTest(ACH_Prisoner* Prisoner, ESeaCatchType Kind);

	/** G-199, pictures in the editor: the grinder, Seconds after a spoiled fish of this kind was thrown in from there */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void GrindForTest(class ABaitGrinder* Grinder, ESeaCatchType Kind, FVector From, float Seconds);

	/** G-78: a basket with so much corn in it stands there (for pictures) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test", meta = (WorldContext = "WorldContext"))
	static AActor* PopBasketForTest(UObject* WorldContext, int32 Corn, FVector Where, int32 Level = 1);

	/** G-82: levels in the order of UCOMP_PrisonerTools::Pick, Axe...; the ones left out are 1 */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void SetToolLevelsForTest(ACH_Prisoner* Prisoner, const TArray<int32>& Levels);

	/** G-161: dresses this mesh as a row of DT_AvatarPresets, or (no name) as the row given (for pictures) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static bool DressForTest(USkeletalMeshComponent* Body, FName Preset, const FRYAvatarPresetRow& Row);

	/** G-150: pick, axe, rod and headlamp are his, as if he had been at every stand; on the island a prisoner starts without them. Server */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void GiveToolsForTest(ACH_Prisoner* Prisoner);

	/** G-175, server: a find of the mine (row of DT_CaveOddities) with so many cracks lies there */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static AActor* PopFindForTest(UObject* WorldContext, FName Row, FVector Where, int32 Wear = 0);

	/** G-175: every piece that lies about or is carried: "row stone luck wear goods variant kg x y z", one a line */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	static TArray<FString> ListPiecesForTest(UObject* WorldContext);

	/** G-175, server: all that is kept of him in a save, as text. bFill: first he gets something in every field (tools, packs, counts, a weighed
	 *  fish with a stone in it) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FString RecordForTest(ACH_Prisoner* Prisoner, bool bFill);

	/** G-286 (server): the prisoner is caught; Number 1..8 gives him that cell first, 0 leaves him his own. Returns the number of his cell */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static int32 LockUpForTest(ACH_Prisoner* Prisoner, int32 Number = 0);

	/** G-175, server: seconds he still has to sit in the solitary cell */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	static float GetSolitaryLeftForTest(ACH_Prisoner* Prisoner);

	/** G-219, server: what is kept of the parts that hang at the rocket, "look: #number bytes"; Hang > 0: that part hangs now, so far fitted */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static FString RocketWorkForTest(UObject* WorldContext, int32 Hang, const TArray<uint8>& Put, int32 Look);

	/** G-217, server: as if bought from the smuggler; bTonight: the helicopter comes now */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void OrderRocketPartForTest(UObject* WorldContext, FName PartId, bool bTonight);

	/** G-175, server: he lays a fish before him and begins to work on it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	static void LayFishForTest(ACH_Prisoner* Prisoner, FName Kind, float Kg);

private:
	static void RunLater(UWorld* World, float DelaySeconds, TFunction<void()>&& Fn);
};
