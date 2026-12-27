// Rocket Yard - G-109: what every game table of the dorm shares (cards: PistiTable, tiles: OkeyTable): four stools round it, sitting down with
// [F] and getting up again, who sits where, and the clock that keeps anybody from holding the others up. The games themselves are in the tables.
// G-128: they stand in the yard, tea and ashtrays on them. Whoever sits there sees the whole table and what he holds in one view that never
// moves: the mouse moves a pointer over it.
// G-174: that view looks over his shoulder at the table and at whoever sits round it, no longer straight down. One thin line at the lower edge
// says what can be done now.
// G-207: he sits as one sits at a table: his own hand in the lowest third, the others and the tea in the picture. [Tab] held looks at the table from
// above. G-209: nothing stands beside the table any more; the card with the rules and the points opens and closes with [H].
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

/** G-153: somebody at the table wants to play another game */
USTRUCT()
struct FRYTableAsk
{
	GENERATED_BODY()

	/** Which one (255: nobody asks) */
	UPROPERTY() uint8 Kind = 255;
	/** The stool that asks */
	UPROPERTY() uint8 Seat = 0;
	/** Bit per stool: who wants it too */
	UPROPERTY() uint8 Yes = 0;
	/** He was the first at the table: it is changed unless somebody says no in time. Anybody else needs a yes from everybody */
	UPROPERTY() bool bFirst = false;
	/** Server time */
	UPROPERTY() float Until = 0.f;

	bool IsOpen() const { return Kind != 255; }
};

UCLASS(Abstract)
class ROCKETYARD_API ASeatedGameTable : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()
	friend class ATableTea; // G-174: what stands on it

public:
	ASeatedGameTable();

	static constexpr int32 NumSeats = 4;
	/** TactileServerChoice between two hands. KindChoice + game: he wants that one, or says yes to it; NoChoice: he does not, or no longer */
	static constexpr int32 KindChoice = 1010;
	static constexpr int32 NoChoice = 1030;

	/** The table whose stool the prisoner sits on (null: none) */
	static ASeatedGameTable* SatOn(const ACH_Prisoner* Prisoner);
	/** The table seen from a stool: x away from the player, y to his right */
	static FTransform SeatFrame(int32 Seat);
	/** Seated: where the eyes are, from the stool's place on the floor, how far down they look and how wide they see (16:9). It stays like that: whatever
	 *  he holds before his eyes (a glass, a cigarette, his cards) stays there too while he looks from above (G-207). */
	const FVector& GetSeatEye() const { return SeatEye; }
	float GetSeatViewPitch() const { return SeatViewPitch; }
	float GetSeatFov() const { return SeatFov; }
	/** G-178: which way he looks from the stool now, as the stool stands. Only on his own machine is it ever another one than GetSeatViewPitch */
	FRotator GetSeatLook(const ACH_Prisoner* Prisoner) const;
	int32 SeatOf(const ACH_Prisoner* Prisoner) const;

	/** On the machine of whoever sits here: [Tab] went down (ACH_Prisoner::HandleToggleInventory). G-207: he sees the table from above until he lets go of
	 *  it. If that came from another key: until it comes again */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|GameTable")
	void LocalToggleInfo();

	UFUNCTION(BlueprintPure, Category = "RocketYard|GameTable")
	bool IsFromAbove() const { return bFromAbove; }

	/** G-209, on the machine of whoever sits here ([H]): the card with the rules and the points beside the table, or only the line at the lower edge */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|GameTable")
	void LocalToggleRules();

	UFUNCTION(BlueprintPure, Category = "RocketYard|GameTable")
	bool IsInfoOpen() const { return bInfoOpen; }

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Ride; }

	// IRYTactileStation
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual bool TactileLocalKey(ACH_Prisoner* Prisoner, const FKey& Key) override;
	virtual bool TactilePointer(FVector& OutAt) const override;
	virtual ERYStationScreen TactileScreen() const override { return LocalSeat != INDEX_NONE ? ERYStationScreen::Nothing : ERYStationScreen::Whole; }
	virtual float TactileRange() const override { return 260.f; }
	virtual bool TactileDarkensLamp() const override { return true; }

protected:
	/** Time for one move; who let it run out gets the short one until he plays himself again */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "3.0"))
	float TurnSeconds = 25.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "1.0"))
	float AwayTurnSeconds = 5.f;

	/** G-153: somebody got up in the middle of a hand: the server plays his place to the end, this quickly */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "0.1"))
	float GoneTurnSeconds = 1.2f;

	/** G-153: after so many moves in a row that the server had to make for him he is taken off his stool */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "1"))
	int32 MaxAutoMoves = 3;

	/** G-153: how long a wish for another game stands, and how long whoever got a no has to wait before he asks again */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "1.0"))
	float AskSeconds = 5.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "0.0"))
	float AskPause = 8.f;

	/** G-139: how fast the pointer is, as degrees of view for one unit of the mouse (the view itself turns 2.5). G-174: 0.9 in the wider view is the
	 *  pointer of Windows at 1920 x 1080: one way of the mouse is always the same part of the picture, on every screen and at every frame rate.
	 *  The player's own mouse setting comes on top */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "0.1"))
	float PointerSpeed = 0.9f;

	/** G-178: with the right button held the mouse turns the view: degrees for one unit of the mouse */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|GameTable", meta = (ClampMin = "0.1"))
	float TurnSpeed = 1.5f;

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

	UPROPERTY(Replicated)
	FRYTableAsk Ask;

	// ---- the measures of SM_Yard_Table; a table with others sets them in its constructor
	/** The cloth */
	static constexpr float ClothHeight = 58.f;
	/** G-214: the table is that much wider and longer than its model: room for the game. As high as before; whoever sits there is as far from its edge */
	static constexpr float TableWide = 1.35f;
	/** From its middle to the edge of the cloth, and of the wood */
	static constexpr float ClothHalf = 62.4f;
	static constexpr float WoodHalf = 66.f;
	/** From the middle of the table to a stool: somebody sits on it / it is pushed under the table */
	float StoolOut = 88.f;
	float StoolIn = 69.f;
	/** The view that holds the whole table and the own hand or rack. G-207: from where his head is, no longer from above it: his rack is in the lowest third,
	 *  and he sees the faces of the others. (G-174 looked from behind his shoulders, (-39, 0, 146), -32.3 and 84: too far away; G-178 from above the edge of
	 *  the table, (-11, 0, 134), -46 and 70: nobody was to be seen; G-207 from (-18, 0, 128), -33 and 85.) G-214: the table and the game come first and
	 *  fill the picture; of the others he sees the hands and what they hold. Also at 4:3; wider screens see more on both sides. */
	FVector SeatEye = FVector(-20.f, 0.f, 146.f);
	float SeatViewPitch = -42.f;
	float SeatFov = 78.f;
	/** G-207: the same while [Tab] is held: the whole cloth with its four corners */
	FVector TopEye = FVector(30.f, 0.f, 188.f);
	float TopPitch = -70.f;
	float TopFov = 78.f;
	/** So long the way there or back takes */
	static constexpr float TopSeconds = 0.2f;
	/** The card with the rules stays beside the far half of the table: what lies near him on the right is his own */
	static constexpr float PanelHeight = 0.36f;
	/** G-174: the thin line, above the lower edge of the screen (the hotbar is hidden here): it covers the wood of the table and nothing on it */
	static constexpr float LineOffset = 12.f;
	/** In a corner on the right of every stool (as SeatFrame), clear of all that is played */
	FVector2D TeaSpot = FVector2D(-55.f, 40.f);
	FVector2D AshtraySpot = FVector2D(-43.f, 47.f);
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
	/** This stool plays the hand that runs, whether somebody still sits there or not */
	virtual bool IsInHand(int32 Seat) const { return false; }
	/** Somebody has sat down, between two hands or back on the stool he left in this one */
	virtual void SeatTaken(int32 Seat) {}
	/** Somebody is gone (already out of Sitters). Two that are left play the hand to its end. */
	virtual void SeatLeft(int32 Seat, const FString& Name) {}
	/** The games that can be played here, which one it is now, and another one (nobody plays) */
	virtual int32 NumGameKinds() const { return 1; }
	virtual int32 GetGameKind() const { return 0; }
	virtual const TCHAR* GameKindName(int32 Kind) const { return TEXT(""); }
	virtual void ChangeGameKind(int32 Kind) {}
	/** "Ali 23, Veli 41": for whoever stands at the table and looks at it (empty: nothing to tell yet) */
	virtual FString ScoreLine() const { return FString(); }

	// ---- server
	/** Only: that stool or none (INDEX_NONE: the nearest free one) */
	bool SitDown(ACH_Prisoner* Prisoner, APC_PrisonerController* Player, int32 Only = INDEX_NONE);
	/** Frees the stool */
	void Leave(int32 Seat);
	void StandUp(ACH_Prisoner* Prisoner, int32 Seat) const;
	/** Whoever is no longer really there (gone, knocked out, carried off) is taken off his stool */
	void VacateLost();
	void Tell(int32 Seat, const FString& Message) const;
	void TellAll(const FString& Message) const;
	/** The seat of a player who may speak for himself here (none: INDEX_NONE) */
	int32 SeatOfPlayer(const APC_PrisonerController* PC) const;
	/** After every move: he made it himself, or the server did */
	void MarkMove(int32 Seat, bool bByServer);
	/** The server has played a whole turn for him: once too often, and he gets up */
	void CountAutoMove(int32 Seat);
	/** How long whoever has the turn gets, by who sits there */
	float TurnTimeOf(int32 Seat, float Whole) const;
	/** A choice about another game (true: it was one). Between two hands only */
	bool HandleAsk(int32 Seat, int32 Choice);
	void CloseAsk();
	/** Everybody wants it: done */
	void CheckAsk();
	void AskRanOut();
	/** To everybody who sits here or stands near, after so many seconds (the last card has landed) */
	void Announce(const FString& Message, float In);

	// ---- G-153, server: what somebody has collected here is his as long as he is on the server. Whoever sits down or gets up leaves the others' alone.
	struct FCount
	{
		int32 Points = 0;
		/** How many hands of this match he has finished */
		int32 Hands = 0;
	};
	/** By player state (by controller where there is none) */
	TMap<TWeakObjectPtr<const UObject>, FCount> Counts;
	/** Hands finished in this match */
	int32 HandsPlayed = 0;
	static const UObject* KeyOf(const APC_PrisonerController* PC);
	/** What whoever sat down there has. Worse: whoever missed a hand of this match gets the worst count of those who did not (-1 the fewest points, +1 the
	 *  most); 0: he keeps his own, or starts at Start */
	int32 JoinCount(int32 Seat, int32 Start, int32 Worse);
	/** A finished hand: points for whoever sits there; what he has now */
	int32 AddToCount(int32 Seat, int32 Points);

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
	/** "Sen 23, Veli 41" of whoever sits here, from Me on (empty: everybody still has Start) */
	FString ScoresOf(const int16* Totals, int32 Start, int32 Me) const;
	/** The panel while somebody wants another game: the question and the buttons (false: nobody asks) */
	bool AskHud(int32 Me, FRYTactileHudState& Out) const;
	/** What the right button (bAlt) or the left one says about another game (INDEX_NONE: nothing) */
	int32 AskChoice(int32 Me, bool bAlt) const;
	/** "Kalk", the last control of every panel here */
	static FRYTactileHudControl UpControl();
	/** G-174: the mouse as the panels of these tables write it */
	static FText KeyLeft() { return INVTEXT("Sol Tık"); }
	static FText KeyRight() { return INVTEXT("Sağ Tık"); }
	static FText KeyMouse() { return INVTEXT("Fare"); }
	static FText KeyWheel() { return INVTEXT("Tekerlek"); }
	/** G-174, last: makes the full panel the thin line, or a card with the rules while he has it open (G-209) */
	void TrimHud(FRYTactileHudState& Out) const;
	/** G-209: the rules of the game that is played here now, in a few short lines */
	virtual FString RulesText() const { return FString(); }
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
	/** Moves in a row that the server made for him */
	int32 AutoMoves[NumSeats] = { 0, 0, 0, 0 };
	/** Who came when: the first one still here may change the game when nobody minds */
	uint32 SatAs[NumSeats] = { 0, 0, 0, 0 };
	uint32 SatLast = 0;
	/** Who sits there, or got up in the middle of the hand: he may have his stool back until it ends. APS_Prisoner::GetPlayerKey: so also one whose
	 *  connection broke and who is back (G-175) */
	FString KeptFor[NumSeats];
	static FString SeatKeyOf(const APC_PrisonerController* PC);
	/** Server time: not before that may he ask for another game again */
	float AskAgainAt[NumSeats] = { 0.f, 0.f, 0.f, 0.f };
	FTimerHandle TurnTimer;
	FTimerHandle WatchTimer;
	FTimerHandle AskTimer;
	FTimerHandle AnnounceTimer;

	// ---- the local player's own view
	TWeakObjectPtr<ACH_Prisoner> LocalSitter;
	int32 LocalSeat = INDEX_NONE;
	/** Where the mouse has moved the pointer: to the right and up, one before the eye */
	FVector2D Pointer = FVector2D::ZeroVector;
	/** G-178: how far he has turned his view away from the one that shows the table (pitch and yaw). [T] takes it back */
	FRotator ViewTurn = FRotator::ZeroRotator;
	/** The right button is down, and so many degrees the mouse has moved since */
	bool bTurning = false;
	double TurnMoved = 0.0;
	/** His view in the world */
	FRotator ViewNow() const;
	/** G-207: he looks from above; [Tab] is what he holds for it (otherwise it stays until the key comes again); how far his eyes are on the way, 0..1 */
	bool bFromAbove = false;
	bool bTabHeld = false;
	float TopShare = 0.f;
	/** Where his eyes are now, from the stool's place on the floor, and how wide they see */
	FVector EyeNow() const;
	float FovNow() const;
	/** For TactileLocalInput: the right button turns the view while it is held. Let go without a move it was a click, and Action becomes that AltPress.
	 *  False: there is nothing to do for the game. */
	bool TakeTurnButton(ERYTactileAction& Action);
	/** He came to the table seeing himself from behind, and gets that view back */
	bool bWasThirdPerson = false;
	/** G-209: he has the card with the rules and the points open */
	bool bInfoOpen = false;
	/** G-174: his eye is behind his shoulders now: whoever stands there is left out of this one view (nobody else notices) */
	void KeepViewFree(bool bSits);
	TArray<TWeakObjectPtr<AActor>> LeftOut;
	TWeakObjectPtr<APlayerController> LeftOutFor;
	double NextLook = 0.0;
	/** What the pointer points at, as if he looked there */
	FRYTactileAim PointerAim() const;
	/** Moves the pointer onto a point of the world, as the mouse would */
	void PointAt(const FVector& World);
};
