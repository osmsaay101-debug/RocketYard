#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Core/RY_PersistTypes.h"
#include "COMP_Smoking.generated.h"

class ACH_Prisoner;
class UAnimSequence;
class UAudioComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;
class UWBP_SmokeHud;
struct FRYCanteenRow;
struct FRYSmokeHud;

/** What the owner wants; what comes of it is the server's */
UENUM()
enum class ERYSmokeWish : uint8
{
	/** The key: takes one out of the pack, puts an unlit one back, throws a lit one away */
	Key,
	Light,
	DrawOn,
	DrawOff,
	/** Lets the smoke out as a ring */
	Ring,
	/** An unlit one: the next brand in his pocket */
	NextBrand,
	/** G-174: throws the lit one away, burnt down or not */
	Flick,
	/** Taps the ash into an ashtray within reach; stubs the cigarette out in it */
	Ash,
	Stub
};

/** A short thing everybody sees and hears */
UENUM(BlueprintType)
enum class ERYSmokeFx : uint8
{
	None,
	TakeOut,
	Light,
	Blow,
	Ring,
	Cough,
	Flick,
	Ash,
	Stub
};

/** The clips of one body: where its lips are decides where the hand goes */
USTRUCT(BlueprintType)
struct FRYSmokeClips
{
	GENERATED_BODY()

	/** One-shots by ERYSmokeFx */
	UPROPERTY(EditDefaultsOnly, Category = "Smoking")
	TArray<TObjectPtr<UAnimSequence>> Shots;

	/** The loop with the hand at the lips */
	UPROPERTY(EditDefaultsOnly, Category = "Smoking")
	TObjectPtr<UAnimSequence> Draw;
};

/** The cigarette in his hand */
USTRUCT()
struct FRYSmokeState
{
	GENERATED_BODY()

	static constexpr uint8 NoProduct = 255;
	/** The paper burns down in so many steps */
	static constexpr uint8 Steps = 60;

	/** Row of DT_Canteen, counted from the top; NoProduct = nothing in his hand */
	UPROPERTY()
	uint8 Product = NoProduct;

	UPROPERTY()
	uint8 Left = Steps;

	UPROPERTY()
	bool bLit = false;

	UPROPERTY()
	bool bDrawing = false;
};

/**
 * G-126: smoking. The canteen sells packs, they stay in his pocket (nobody else is told). [7] takes a cigarette out, a click lights
 * it, and holding the button draws on it: the longer, the bigger the cloud when he lets go, but too long and he coughs. The right
 * button lets the smoke out as a ring. It burns away by itself, faster while he draws; then the butt flies off.
 *
 * G-142: at a card or okey table the mouse belongs to the game. There [7] takes one out and lights it, and holding it draws. On his own
 * screen only its tip stands in the lower right corner, without hands; the others see it in his hand as always.
 *
 * G-174: a pack holds as many as its row says (20), and every one that is lit takes exactly one out; the last one makes the empty pack fly
 * away too. How many are left stands on the pack while he has it out, and on a small card in the corner (UWBP_SmokeHud). [Q] throws a lit
 * one away at any moment. At an ashtray of a game table, sitting there or standing beside it, [R] taps the ash off, and holding it stubs
 * the cigarette out. [X] is a sip of the tea before him there (ATableTea).
 *
 * The client only says what he wants (Server_Wish). How long he drew, how much is left and whether he coughs the server works out from
 * its own clock. The hand on the own screen does not wait for it.
 */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_Smoking : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Smoking();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	// ---- every machine
	bool IsOut() const { return State.Product != FRYSmokeState::NoProduct; }
	bool IsLit() const { return IsOut() && State.bLit; }
	/** As this machine knows it; his own does not wait for the server */
	bool IsDrawing() const;
	/** He has a cigarette in his hand (null: no) */
	static bool Smokes(const ACH_Prisoner* Prisoner);
	/** The hand at the lips of this body */
	UAnimSequence* DrawClipOf(const USkeletalMesh* Body) const { return ClipsOf(Body).Draw; }

	// ---- owning client
	void HandleKey();
	void HandleKeyRelease();
	/** Left and right button; true = it was for the cigarette */
	bool HandlePress();
	void HandleRelease();
	bool HandleAltPress();
	/** G-174, the drop key: true = he throws a lit one away with it */
	bool HandleFlickKey();
	/** Short: taps the ash off; held: stubs it out. Only beside an ashtray */
	void HandleAshKey();
	void HandleAshKeyRelease();
	/** At a game table: a sip of the tea before him */
	void HandleTeaKey();
	/** Cigarettes in his pocket, all brands, with an unlit one in his hand */
	int32 CountInPocket() const;
	/** G-174, the pack of the brand he smokes or would take next: so many are left in it, of so many, and whole ones besides. False: he has none */
	bool GetOpenPack(int32& OutLeft, int32& OutSize, int32& OutMore) const;
	/** "17/20" */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Smoking")
	FString GetPackText() const;
	/** What the card in the corner says (false: nothing) */
	bool GetHud(FRYSmokeHud& Out) const;
	/** The line for what he holds, empty when there is nothing to say */
	FText GetPrompt() const;

	// ---- server
	/** Into his pocket; false = there is no more room for this brand */
	bool ServerAdd(FName Brand, int32 Count);
	bool HasRoomFor(FName Brand, int32 Count) const;
	/** So many more of it */
	int32 RoomFor(FName Brand) const;
	/** The drop key: a lit one flies off, with an unlit one its whole pack lies on the ground. False = there is no room */
	bool ServerDrop();
	/** Server, G-182: he takes something else into this hand: the burning one is thrown away, another one goes back into the pack */
	void ServerFreeHand();
	/** What is saved of him: with the unlit one in his hand */
	TArray<FRYPocketPack> GetPacks() const { return Packs; }
	void RestorePacks(const TArray<FRYPocketPack>& Saved);
	/** So many are in a new pack of it */
	int32 PackSizeOf(FName InBrand) const;
	/** So many are left in the one he takes from, when he has Count of them */
	static int32 LeftInPack(int32 Count, int32 Size) { return Count > 0 ? (Count - 1) % FMath::Max(1, Size) + 1 : 0; }

	/** Tests: one of his keys ("7", "Q", "R", "X") on his own machine */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Key(const FString& Key, bool bDown);
	/** Tests: "7 1 17/20": the product in his hand (255: none), whether it burns, his pack */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString Debug_State() const;
	/** Tests: everything that can keep his keys from working, as this machine sees it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString Debug_Why() const;

	/** Pictures in the editor (never in a game): Seconds after Fx began, drawn on for Drawn seconds before it. Left: share of the paper */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	FString Debug_Picture(USkeletalMesh* Look, int32 Product, ERYSmokeFx Fx, float Drawn, float Seconds, float Left, bool bLit, bool bOwnView, float Pitch, FVector SeenFrom);

	// ---- settings
	/** So many of one brand fit into the pocket */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "1", ClampMax = "200"))
	int32 PocketRoom = 60;

	/** G-174: [R] held so long stubs it out (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "0.1"))
	float StubHold = 0.45f;

	/** The pack stays in the view for so long after he took one out (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "0"))
	float PackStays = 2.6f;

	/** It burns so much faster while he draws */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "1"))
	float DrawBurnScale = 6.f;

	/** A cough costs so much energy; 100 is a full bar */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "0"))
	float CoughEnergy = 10.f;

	/** A ring needs a draw of at least so long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "0"))
	float RingDraw = 0.6f;

	/** The server takes at most one wish in so long (s); letting go of the button always counts */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking", meta = (ClampMin = "0.02"))
	float WishCooldown = 0.12f;

protected:
	UPROPERTY(ReplicatedUsing = OnRep_State)
	FRYSmokeState State;

	/** Only his own machine knows it */
	UPROPERTY(Replicated)
	TArray<FRYPocketPack> Packs;

	/** The brand he takes next; his own machine too: the card in the corner speaks of it */
	UPROPERTY(Replicated)
	FName Brand;

	UFUNCTION()
	void OnRep_State();

	UFUNCTION(Server, Reliable)
	void Server_Wish(ERYSmokeWish Wish);

	/** G-174: a sip from the glass of his own stool; who, how far and how often: ATableTea::ServerSip */
	UFUNCTION(Server, Reliable)
	void Server_SipTea();

	/** Looks and sounds only. Unreliable: what matters is replicated above. Amount: 0..255, how big the cloud is */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Fx(ERYSmokeFx Fx, uint8 Amount);

	// ---- looks
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TObjectPtr<UStaticMesh> CigaretteMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TObjectPtr<UStaticMesh> ButtMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TObjectPtr<UStaticMesh> LighterMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TObjectPtr<UStaticMesh> FlameMesh;

	// ---- the own view (cm; x forward, y right, z up): the end of the filter, where the tip points, where the fingers point across it
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector RestAt = FVector(38.0, 11.0, -15.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector RestAxis = FVector(0.80, 0.10, 0.45);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector RestFront = FVector(-0.1, -0.63, 0.76);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector MouthAt = FVector(18.0, 1.0, -12.5);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector MouthAxis = FVector(0.88, -0.22, 0.42);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector MouthFront = FVector(0.1, -0.5, 0.85);
	/** The pack, its axis and its front, and the filter when the fingers have it */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PackAt = FVector(33.0, -7.0, -22.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PackAxis = FVector(-0.2, 0.22, 0.95);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PackFront = FVector(-0.95, 0.3, -0.2);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PullAt = FVector(30.0, -2.0, -14.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PullAxis = FVector(0.5, -0.6, -0.55);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector PullFront = FVector(0.25, -0.5, 0.8);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector LighterAxis = FVector(-0.05, 0.1, 1.0);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector LighterFront = FVector(-0.6, 0.8, 0.0);

	/** G-142, in the still view from the stool of a game table: where its tip is and where it points, in the hand that is not seen (the lower
	 *  right corner) and at the lips (below the edge, beside the rack). Neither covers a card or a tile. */
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector TableTip = FVector(30.0, 18.6, -9.4);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector TableAxis = FVector(0.58, -0.42, 0.69);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector TableDrawTip = FVector(28.0, 11.8, -10.9);
	UPROPERTY(EditAnywhere, Category = "RocketYard|Smoking|Own view")
	FVector TableDrawAxis = FVector(0.76, 0.63, -0.11);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	FRYSmokeClips Clips;

	/** G-174: what a seated one does at the ashtray */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TObjectPtr<UAnimSequence> SeatedReach;

	/** Bodies (names of their meshes) with a mouth somewhere else */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Looks")
	TMap<FName, FRYSmokeClips> BodyClips;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> PackSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> LighterOpenSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TArray<TObjectPtr<USoundBase>> LighterStrikeSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> LighterCloseSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> DrawLoop;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TArray<TObjectPtr<USoundBase>> BlowSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TArray<TObjectPtr<USoundBase>> CoughSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> FlickSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundBase> OutSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Smoking|Sounds")
	TObjectPtr<USoundAttenuation> CloseSounds;

private:
	friend class UCOMP_SeaJunk; // G-165: a rotten sock makes him cough (Cough)
	friend class FRYSmokePackTest;
	ACH_Prisoner* Prisoner() const;
	const FRYSmokeClips& ClipsOf(const USkeletalMesh* Body) const;
	const FRYCanteenRow* Row() const;
	/** His hands are free for it: as for a drink, no tool, nothing else from a counter, not in the water */
	bool CanSmoke() const;
	/** G-142: he sits at a card or okey table */
	bool AtTable() const;
	/** Lets go of the button that draws */
	void Release();
	/** Own machine: no window is open, and he is awake */
	bool KeysAreHis() const;
	/** Own machine: he sees it at once, the server hears of it */
	void WishAtOnce(ERYSmokeWish Wish, ERYSmokeFx Fx);
	/** [R] at an ashtray: the one of his table, or one before him within reach */
	bool SeesAshtray() const;
	void WishAtTray(ERYSmokeWish Wish, ERYSmokeFx Fx);
	void Changed();
	void Wake() { SetComponentTickEnabled(true); }

	// ---- server
	double Now() const;
	void TakeOut();
	void PutBack();
	void Light();
	void EndDraw(bool bRing);
	void Cough();
	void Flick();
	/** It leaves his hand burning, or into the ashtray */
	void LoseIt(ERYSmokeFx Fx, float Seconds);
	/** G-174, the only place where one leaves the pocket for good: once for every one that is lit */
	void SpendOne();
	/** He has the last one of a pack in his hand */
	bool IsLastOfPack() const;
	void ServerTick(float DeltaTime);
	FRYPocketPack* PackOf(FName InBrand);
	const FRYPocketPack* PackOf(FName InBrand) const { return const_cast<UCOMP_Smoking*>(this)->PackOf(InBrand); }
	/** The brand in his hand (none: nothing in it) */
	FName BrandInHand() const;

	double NextWish = 0.0;
	/** The hands are busy until then */
	double BusyUntil = 0.0;
	/** The flame has got it then; 0 = he is not lighting it */
	double LitAt = 0.0;
	double DrawnSince = 0.0;
	/** Burnt down: it flies off then; 0 = not yet */
	double FlickAt = 0.0;
	/** At a table: it is lit as soon as it is out of the pack */
	bool bLightNext = false;
	bool bToldAtTable = false;
	/** Share of the paper that is left, finer than what is replicated */
	float PaperLeft = 1.f;

	// ---- looks (this machine)
	void Begin(ERYSmokeFx Fx, float Amount);
	void ShowTick(float DeltaTime);
	/** Shows the thing in the hand; bOwnView: it hangs on the eyes, at InView, otherwise on the body's bone, at InHand */
	void Hang(TObjectPtr<UStaticMeshComponent>& Thing, UStaticMesh* Mesh, bool bShown, bool bOwnView, FName Bone, const FTransform& InView, const FTransform& InHand);
	void HideAll();
	/** G-174: the cigarette leaves his fingers, or the crushed empty pack does */
	void ThrowCigarette(bool bOwnView);
	void ThrowPack(bool bOwnView);
	/** The own view: from Held to the ashtray and back */
	FTransform OverTray(const FTransform& Held, bool bLips) const;
	/** Ash falls into the tray; smoke of the one that was pressed out */
	void AshFalls() const;
	void StubSmokes() const;
	void PlayAtTray(USoundBase* Sound, float Volume) const;
	/** "17/20" on the pack that he holds before him */
	void ShowPackNumber(bool bShown);
	/** The card in the corner (a timer) */
	void RefreshHud();
	void PlayAtMouth(USoundBase* Sound, float Volume = 1.f) const;
	USoundBase* AnyOf(const TArray<TObjectPtr<USoundBase>>& Sounds) const;
	/** Where the smoke comes out of him, and which way */
	void MouthNow(bool bOwnView, FVector& OutAt, FVector& OutWay) const;
	void SmokeTick(float DeltaTime, bool bOwnView, const FLinearColor& Tint);
	bool WasOnScreen() const;
	/** Where his own view hangs on: his eyes, or the stool of a game table and the still view from there */
	USceneComponent* EyeParent(FTransform& OutEye) const;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Cigarette;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Lighter;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Flame;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Pack;
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> DrawSound;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PackLabel;
	UPROPERTY(Transient)
	TObjectPtr<UTextRenderComponent> PackNumber;
	UPROPERTY(Transient)
	TObjectPtr<UWBP_SmokeHud> Hud;
	FTimerHandle HudTimer;

	/** Owner: the button is down */
	bool bHeld = false;
	/** It is [7], at a table: the mouse plays on meanwhile */
	bool bKeyHeld = false;
	double HeldSince = 0.0;
	bool bWasDrawing = false;
	/** What he sees of himself keeps his hands busy until then */
	double LocalBusyUntil = 0.0;
	/** So often he has drawn since the game began: the hint goes when he knows it */
	int32 TimesDrawn = 0;
	/** G-174: since then [R] is down; below 0 it is not */
	double AshKeySince = -1.0;
	/** What his own key began at once, by ERYSmokeFx: the server's word for it changes nothing then */
	double BeganHimself[static_cast<int32>(ERYSmokeFx::Stub) + 1];
	/** It has left his fingers; the server's answer may still be under way */
	double LetGoAt = -100.0;

	/** G-174: the ashtray that this is about */
	FTransform Tray;
	bool bTrayKnown = false;
	/** It was the last one: the empty pack flies when it is lit */
	bool bPackEmpty = false;
	/** The own view: how far the pack is up, and since when it is out */
	float PackUp = 0.f;
	float PackClock = 100.f;

	ERYSmokeFx Act = ERYSmokeFx::None;
	float ActAge = 0.f;
	float ActAmount = 0.f;
	int32 ActStep = 0;
	/** The brand it was, for what is still seen after it has left his hand */
	uint8 ShownProduct = FRYSmokeState::NoProduct;
	float ShownLeft = 1.f;
	float Mouth = 0.f;
	float Glow = 0.f;
	float ThreadClock = 0.f;
	float PuffDebt = 0.f;
	int32 PuffsBlown = 0;
	int32 CoughBursts = 1;
	/** Where the filter was while he drew, seen from the head bone: there the smoke comes out */
	FVector LipsInHead = FVector::ZeroVector;
	bool bLipsKnown = false;
	bool bDrawSounds = false;
	/** Where the cigarette, the lighter and the pack lie in the hands of this body */
	TWeakObjectPtr<const USkeletalMesh> HoldsOf;
	FTransform Holds[3];
};
