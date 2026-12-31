// Rocket Yard - G-52: the absurd things that come out of the mine's soil (DT_CaveOddities): a drum, a horn, a duck, a golden toilet...
// Each can be carried, played with and sold at the quota stand. The server runs the physics and decides everything; clients follow it.
// A thing that lies still is kinematic and ticks a few times a second only.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/DataTable.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Tactile/RYTactileFX.h"
#include "CaveOddity.generated.h"

class ACaveHopper;
class ATuktuk;
class ACH_Prisoner;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
struct FCollisionQueryParams;
struct FRYSavedGoods;
class UDataTable;
class URYCharacterAnimInstance;
class UShapeComponent;
class USoundAttenuation;
class USoundBase;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ECaveOddity : uint8
{
	/** Beats with every step of whoever carries it; guards come to look */
	Drum,
	/** Blows everybody in front away */
	Horn,
	/** Its carrier's voice is heard on the whole island */
	Megaphone,
	/** Squeaks when stepped on or squeezed */
	Duck,
	/** Turns to the nearest prisoner while nobody looks at it */
	Gnome,
	/** Coloured spots of light when a lamp shines on it */
	Disco,
	/** Rolls and knocks prisoners over */
	Bowling,
	/** For two carriers; somebody can sit on it */
	GoldToilet,
	/** G-75: a piece of stone or an ore of the mine; goes into the hopper of the cart. The row's Size is that of a piece of four stones */
	Loot,

	// ---- G-165: junk from the fishing hook, worth nothing. Everything from here on is junk (IsJunk). What somebody wears of it is in UCOMP_SeaJunk
	/** Whoever walks over it slips, and so does the soap */
	Soap,
	/** Ticks, then it goes off; in the sea it only splashes */
	SeaMine,
	/** Sticks to a face */
	Undies,
	/** Stinks: people cough, and guards keep away from whoever carried it */
	Sock,
	/** Runs after people by itself and bites the trouser leg */
	Dentures,
	/** Goes onto a head and gets stuck there */
	DiverHelmet,
	/** Goes round somebody; whoever he bumps into flies */
	SwimRing,
	/** One makes him limp, two make him run */
	YellowBoot,

	// ---- G-240: from the black market; no junk and no find of the mine (IsShop). CaveOddityShop.cpp
	/** Thrown it bursts where it comes down: ASmokeCloud */
	SmokeBomb,
	/** Wound up it rings after a while, and guards come to look */
	AlarmClock,
	/** G-342: from a tree. Thrown it breaks where it comes down, and its bees run after whoever is there: ABeeSwarm */
	Beehive,
	/** G-354: the drill of the mine, one of it, a class of its own: ARockDrill */
	RockDrill
};

/** One absurd find (DT_CaveOddities) */
USTRUCT(BlueprintType)
struct FCaveOddityRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") FString DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") ECaveOddity Kind = ECaveOddity::Drum;
	/** Origin in the middle of the underside (balls: the centre), +X = the front */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") TSoftObjectPtr<UStaticMesh> Mesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") int32 Value = 300;
	/** G-89, stone, ores and goods: how the model lies in the body (a log across, a fish on its side) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") FRotator MeshTurn = FRotator::ZeroRotator;
	/** G-78, G-118: a basket: the ItemId of what goes in. How much of it: DT_ToolUpgrades, by the basket's level. Range = how near it has to stand to catch what somebody gets */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") FName BasketFor;
	/** G-103: > 0 = a bought tool somebody let go of: the slot of UCOMP_PrisonerTools it goes back into */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") int32 ToolSlot = 0;
	/** G-103: drawn together with Mesh, from the same origin (the chainsaw's bar) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Find") TSoftObjectPtr<UStaticMesh> SecondMesh;

	/** The physical body (cm): length, width, height; a ball uses the height */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") FVector Size = FVector(30.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") bool bBall = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") float MassKg = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") float LinearDamping = 0.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") float AngularDamping = 0.8f;
	/** Never lies on its side */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") bool bUpright = false;
	/** Nobody walks through it while it stands about */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Body") bool bBlocksPeople = false;

	/** Walking speed of its carrier, 1 = as fast as ever */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float Pace = 0.9f;
	/** > 0: a second prisoner can take the other side; the speed of both then */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float PaceOfTwo = 0.f;
	/** The two let go when they are further apart than this (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float LetGoDistance = 260.f;
	/** Centre of the held thing: before the own eye, or with bAtBelly before the body's middle (the same for everybody) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") FVector HoldOffset = FVector(48.0, 0.0, -22.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") bool bAtBelly = false;
	/** Size of the two arms round it in the own view, 0 = none */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float ArmsScale = 0.f;
	/** G-156: a hit that takes or gives more speed than this (cm/s) cracks it; a fall out of the hands is about 450. 0 = it never breaks */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float BreakSpeed = 0.f;
	/** G-156: its speed when it is thrown with a full swing (cm/s): the lighter, the faster. 0 = nobody can throw it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Carry") float ThrowSpeed = 0.f;

	/** How far it works (cm): the drum for guards, the horn's blast, the megaphone's voice, the gnome's attention, the lamp on the disco ball */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float Range = 600.f;
	/** Half the angle: of the horn's blast, of a look at the gnome, of the lamp's beam */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float HalfAngle = 35.f;
	/** Shortest time between two uses; for the drum also between two alarms of the guards (s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float Cooldown = 1.f;
	/** Speed (cm/s) the horn throws people with, or of a fully charged roll of the bowling ball */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float Force = 0.f;
	/** Upward part of a throw */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float Lift = 200.f;
	/** Bowling: speed of a roll that was not charged, slowest speed that still knocks somebody over, time to a full charge */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float WeakForce = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float HitSpeed = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float ChargeTime = 0.f;
	/** Degrees per second: the gnome, the lit disco ball */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") float TurnSpeed = 0.f;
	/** Drum: how many guards come to look at one alarm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") int32 GuardsCalled = 0;
	/** Toilet: where a seated body belongs, from the middle of the underside */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Use") FVector SeatOffset = FVector::ZeroVector;
};

/** Something everybody hears and sees once */
UENUM()
enum class ECaveOddityFx : uint8 { Thud, Beat, Honk, Squeak, Squeal, Flush, Strike, Sit, Crack, Swing, Catch, Boom, Geyser, Slip, Splash };

UCLASS()
class ROCKETYARD_API ACaveOddity : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class ARockDrill;

public:
	ACaveOddity(const FObjectInitializer& ObjectInitializer);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnRep_ReplicatedMovement() override;
	virtual void OnRep_AttachmentReplication() override;
	virtual void PostNetReceive() override;

	/** Server: the find of this row appears and is tossed out; null without such a row */
	static ACaveOddity* Pop(UWorld* World, FName Row, const FVector& Where, const FVector& Toss) { return Make(World, Row, 0, NoLuck, Where, Toss); }
	/** G-75, server: a piece of stone, or (Stone = 0) one find (row of DT_CaveLuck); SafeSpot = where it comes back to when it gets lost */
	static ACaveOddity* PopLoot(UWorld* World, int32 Stone, uint8 Luck, const FVector& Where, const FVector& Toss, const FVector& SafeSpot);
	bool IsLoot() const { return LootStone > 0 || LootLuck != NoLuck; }
	int32 GetLootStone() const { return LootStone; }
	uint8 GetLootLuck() const { return LootLuck; }
	/** More stones are a bigger piece: 1 = as big as the row says */
	static float SizeOfStone(int32 Stone);
	/** G-75: pieces that lie about do not stop a blow of the pick */
	static void IgnoreLoot(const UWorld* World, FCollisionQueryParams& Params);

	// ---- G-156: a dear find cracks when it hits something hard, and any single piece can be thrown and caught in the air ----
	static constexpr int32 MaxWear = 3;
	/** Server: so many cracks; what cannot break (goods, stone, the rubber duck) keeps none */
	void SetWear(int32 NewWear);
	int32 GetWear() const { return Wear; }
	/** The row says how hard a hit it takes; goods of the quota never wear, whatever the row says */
	bool CanWear() const;
	/** Server: it was in somebody's hands before (it comes out of the cart): the next hard hit counts */
	void NoteHandled() { bHandled = true; }
	/** What so many cracks leave of a price: 100, 75, 50, 25 % */
	static int32 WornValue(int32 Value, int32 InWear);
	/** Behind the name: ", çatlak"; nothing for a whole one */
	static const TCHAR* WearWords(int32 InWear);
	/** Server: somebody was thrown off his balance: something dear falls out of his hands and is not put down gently */
	static void KnockFrom(ACH_Prisoner* Who);
	/** One piece that one prisoner can swing: no basket, no tool, nothing that takes two */
	bool CanBeThrown() const;
	/** So long the key is held for a throw at all, and for the hardest one (s) */
	static constexpr float ThrowHoldLeast = 0.25f;
	static constexpr float ThrowHoldFull = 0.8f;
	/** Server: he throws what he carries where he looks. HoldSeconds is only what his machine says; false = it cannot be thrown (from) here */
	static bool HandleThrow(ACH_Prisoner* Prisoner, float HoldSeconds);
	/** Server and his own machine: whose throw it is; he cannot catch it himself in the first moment */
	void NoteThrown(const ACH_Prisoner* By);
	/** The piece that flies by within his reach while his hands are empty; the server and his own machine ask the same */
	static ACaveOddity* CatchInReach(const ACH_Prisoner* Prisoner);
	/** Capital letters, the Turkish ones too (FString::ToUpper knows only a to z) */
	static FString Upper(const FString& Text);

	// ---- G-89: goods (wood, corn, fish, stone...): every piece is picked up and put down by hand. CaveOddityGoods.cpp ----
	/** Goods are pieces in the world; everything else stays in the bag */
	static bool IsGoods(const FInventoryItemData& Item) { return !Item.ItemId.IsNone() && Item.Category == EItemCategory::LegalQuota && Item.HiddenContrabandId.IsNone(); }
	bool IsGoodsPiece() const { return !Goods.ItemId.IsNone(); }
	/** Server: one piece appears; Item.Quantity > 1 = a crate with that many inside */
	static ACaveOddity* PopGoods(UWorld* World, const FInventoryItemData& Item, const FVector& Where, const FVector& Toss, const FRotator* Facing = nullptr);
	/** Server: what he picked, caught or was given: the first piece into his hands when they are free, the others at his feet */
	static void GiveGoods(ACH_Prisoner* To, const FInventoryItemData& Item, bool bPutToolAway = false);
	/** This piece as goods, a stone of the mine too; false = it is something else */
	bool AsGoods(FInventoryItemData& Out) const;
	/** Server: uses up as many of this piece; it is gone when nothing is left. Returns how many */
	int32 TakeGoods(int32 Count);
	/** How many of these goods he holds (Reach = 0), or holds and has lying round him */
	static int32 CountGoods(const ACH_Prisoner* Prisoner, FName ItemId, float Reach);
	static int32 TakeGoodsFrom(ACH_Prisoner* Prisoner, FName ItemId, int32 Count, float Reach);
	/** Server: gives as much of it as the quota still wants; returns the points. Can destroy it */
	int32 DeliverQuota(class AGM_PrisonIsland* GM);
	FVector GetHalfSize() const { return HalfSize(); }
	ECaveOddity GetKind() const { return Info.Kind; }
	/** G-240, the alarm clock: server time it rings at (0: not wound up), and how often it has called guards since */
	float GetRingsAt() const { return BangAt; }
	int32 GetTimesCalled() const { return Called; }
	/** Goods and stone that ride on this actor */
	static void GoodsOn(const AActor* Carrier, TArray<ACaveOddity*>& Out);
	/** Goods and stone that lie on the ground there */
	static void GoodsNear(const UWorld* World, const FVector& Where, float Reach, TArray<ACaveOddity*>& Out);
	/** Server: thrown off whatever it lies on */
	void Spill(const FVector& Velocity);
	/** G-102, server: lies at this place of the tuktuk's bed from now on; the model slides there (ATuktuk::Stow finds the place) */
	void StowAt(USceneComponent* Bed, const FTransform& OnBed);
	/** Server: lies there from now on; Floor = what it lies on, null = the ground */
	void LayDown(const FTransform& Where, UPrimitiveComponent* Floor);
	static void SaveGoods(const UWorld* World, TArray<FRYSavedGoods>& Out);
	static void LoadGoods(UWorld* World, const TArray<FRYSavedGoods>& In);

	// ---- G-78, G-116, G-118: the baskets for corn and for fish. A piece of goods whose Quantity is what is inside; 0 = empty, which is no goods for anybody ----
	bool IsBasket() const { return !Info.BasketFor.IsNone(); }
	FName GetBasketFor() const { return Info.BasketFor; }
	/** This belongs in this basket, whether there is room or not */
	bool TakesIn(const FInventoryItemData& Item) const { return IsBasket() && Item.ItemId == Info.BasketFor && IsGoods(Item) && !IsTooBig(Item); }
	/** G-163: a fish that no basket holds */
	static bool IsTooBig(const FInventoryItemData& Item);
	/** So many cobs or fish are in it */
	int32 GetInside() const { return IsBasket() ? FMath::Max(0, Goods.Quantity) : 0; }
	int32 GetBasketRoom() const { return FMath::Max(0, GetBasketMost() - GetInside()); }
	/** G-116: what a basket of its level holds (DT_ToolUpgrades) */
	int32 GetBasketMost() const;
	/** G-163: how much it weighs with everything in it (kg) */
	float GetKg() const;
	/** G-163, server: it has lain on the scale, its name says how heavy it is from now on */
	void NoteWeighed();
	/** G-163, server: what kind of goods it is and how much of it */
	const FInventoryItemData& GetGoods() const { return Goods; }
	/** A fish nobody has opened yet */
	bool IsWholeFish() const { return !IsBasket() && Goods.ItemId == FName(TEXT("Fish")); }
	/** So many cobs are seen in the corn basket, and how much higher they lie (G-82) */
	int32 GetCobsShown() const { return IsCornBasket() ? GetHeapShown() : 0; }
	float GetCobsLift() const { return IsCornBasket() && BasketLevel >= 3 ? 5.f : 0.f; }
	/** Server: whoever takes the basket makes it as good as his own level; it never gets worse */
	void RaiseBasket(int32 ToLevel);
	/** The row of the basket for these goods; None = there is none */
	static FName BasketRowFor(FName ItemId);
	/** Server: an empty basket for these goods (ItemId) appears */
	static ACaveOddity* PopEmptyBasket(UWorld* World, FName For, const FVector& Where, int32 Level = 1);
	/** Server: a corn basket with so much corn in it, as far as it has room */
	static ACaveOddity* PopBasket(UWorld* World, int32 Corn, const FVector& Where, int32 Level = 1);
	/** Server: an empty basket into his free hands. When there are Most already, the empty one that has lain about longest is fetched; false = none left */
	static bool GiveBasket(ACH_Prisoner* To, FName For, int32 Most);
	static int32 CountBaskets(const UWorld* World, FName For);
	/** Server: every piece keeps its own name and worth in there. Returns how many of them found room; bAll = there is room for all of them (saves) */
	int32 PutIn(const FInventoryItemData& Item, bool bAll = false);
	/** Server: what he got goes into the basket in his hands, then into those that stand near enough (the row's Range). Returns how many */
	static int32 GiveToBaskets(ACH_Prisoner* To, const FInventoryItemData& Item);

	// ---- G-165: the junk from the fishing hook. CaveOddityJunk.cpp ----
	static bool IsJunk(ECaveOddity What) { return What > ECaveOddity::Loot && !IsShop(What); }
	/** G-240: a thing the smuggler sells; the mine's scale does not buy it */
	static bool IsShop(ECaveOddity What) { return What >= ECaveOddity::SmokeBomb; }
	bool IsShop() const { return IsShop(Info.Kind); }
	/** The row of DT_CaveOddities of what the smuggler calls ItemId; None = he sells no such thing for the hands */
	static FName ShopRow(FName ItemId);
	/** G-241: the cart whose tub he can put the golden toilet he carries into, by where he stands and looks */
	static class ABrakeCart* CartForToilet(const ACH_Prisoner* Prisoner);
	bool IsJunk() const { return IsJunk(Info.Kind); }
	/** Its row in DT_CaveOddities */
	static FName JunkRow(ECaveOddity What);
	/** Server: it appears in his hands; before him when they are not free */
	static ACaveOddity* PopInHands(ACH_Prisoner* Who, FName Row);
	/** Server: it is on its way into his face or round his belly (the toss itself is in Pop) */
	void FlyOnto(ACH_Prisoner* Who);
	/** Server, the teeth: when their spring has run down, and until when they are too dizzy to bite (world time) */
	void WindUp(double InQuietAt, double InStunUntil);
	/** Server: only so many pieces of junk lie about, the oldest go */
	static void TidyJunk(const UWorld* World, int32 Most);

	// ---- G-174: an absurd find of the mine goes into the belt bag and comes out of it as itself. CaveOddityBag.cpp ----
	/** Small and light enough by its Size and MassKg. No goods, no stone, no tool, nothing for two, no junk of the sea (that is worth nothing, and the bag is searched) */
	static bool FitsBag(const FCaveOddityRow& Row);
	static const FCaveOddityRow* RowOf(FName Row);
	/** The find of this row as a thing of the bag; false = it does not go in */
	static bool AsBagItem(FName Row, int32 InWear, FInventoryItemData& Out);
	/** The row of DT_CaveOddities a thing of the bag was made from; None = it is something else */
	static FName BagRow(const FInventoryItemData& Item);
	/** Server: what lay in the bag is a find in the world again, all Item.Quantity of them; 0 = it never was one */
	static int32 PopFromBag(UWorld* World, const FInventoryItemData& Item, const FVector& Where, const FVector& Toss);
	/** Server: he puts what he carries into his bag */
	static void HandleStow(ACH_Prisoner* Prisoner);

	/** The absurd finds the soil can hide: neither the golden toilet nor stone and ores, nor junk of the sea */
	static void AllRows(const UObject* Context, TArray<FName>& OutRows);

	// ---- G-103: the drop key, and a bought tool that lies on the ground. It is never carried in both hands: whoever takes it has it in the belt ----
	bool IsTool() const { return Info.ToolSlot > 0; }
	int32 GetToolSlot() const { return Info.ToolSlot; }
	/** In nobody's hands and tied to nothing (a tuktuk's bed) */
	bool LiesFree() const { return !GetHolder() && !GetAttachParentActor(); }
	/** He has bought this tool himself (or picked it up); one that only the cheat lends him does not count */
	static bool OwnsTool(const ACH_Prisoner* Prisoner, int32 Slot);
	static FString GetToolName(int32 Slot);
	/** Server: the bought tool in his hand is no longer his and lies before him; false = it stays with him */
	static bool DropTool(ACH_Prisoner* From, int32 Slot);
	/** Server: the drop key of somebody who carries a find or holds the other side of one; false = he does neither */
	static bool HandleDrop(ACH_Prisoner* Prisoner);

	FName GetRow() const { return RowName; }
	/** What it is worth now: G-156, a cracked one less. An ore of the mine: what the stand pays for it */
	int32 GetValue() const;
	/** G-156: with its cracks: "Trampet, çatlak" */
	FString GetFindName() const;
	FVector GetSafeSpot() const { return SafeSpot; }
	/** Server: where it comes back to when it gets lost; bGoThere = it moves there now */
	void NewSafeSpot(const FVector& Where, bool bGoThere);

	/** [E] on a find that lies there: into both hands */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	// ---- for the interaction, tool, movement and HUD code of the prisoner; every machine ----
	/** The find this prisoner carries, alone or as the first of two */
	static ACaveOddity* CarriedBy(const ACH_Prisoner* Prisoner);
	/** The find this prisoner holds the other side of */
	static ACaveOddity* HelpedBy(const ACH_Prisoner* Prisoner);
	/** The golden toilet he sits on */
	static ACaveOddity* SatOn(const ACH_Prisoner* Prisoner);
	/** The golden toilet he looks at from near, with empty hands */
	static ACaveOddity* SeatInReach(const ACH_Prisoner* Prisoner);
	/** A heavy find somebody else carries alone and he could take the other side of */
	static ACaveOddity* HelpInReach(const ACH_Prisoner* Prisoner);
	/** Part of the walking speed what he carries leaves him */
	static float PaceOf(const ACH_Prisoner* Prisoner);
	/** G-198: with a fish on his back */
	static constexpr float BackPace = 0.85f;
	/** Line for somebody who carries, helps, sits, or can take the other side; empty for everybody else */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** G-220: the thing that line is about, when it is before him and not in his hands: where its key stands (RYKeyPlaces.cpp) */
	static bool HandsPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace);
	/** G-94: what a use key does with what he holds, helps to carry or sits on; false = nothing, or the station he aims at has it */
	static bool FindHandsUse(const ACH_Prisoner* Prisoner, ERYUse& OutUse);
	/** The use key has to be held to charge it (bowling ball) */
	bool IsCharged() const { return Info.ChargeTime > 0.f; }
	float GetChargeTime() const { return FMath::Max(0.1f, Info.ChargeTime); }

	// ---- G-198: a fish too big for a basket hangs by a rope on his back and leaves the hands free. CaveOddityBack.cpp ----
	/** What hangs on his back, on every machine; one fish at most */
	static ACaveOddity* OnBackOf(const ACH_Prisoner* Prisoner);
	/** A whole fish that no basket holds */
	bool FitsBack() const { return IsWholeFish() && IsTooBig(Goods); }
	/** Server: a fish he has just knocked out; false = it does not belong there, or one hangs there already */
	static bool GiveOnBack(ACH_Prisoner* To, const FInventoryItemData& Item);
	/** Server: out of his hands (or off the ground) onto his back */
	bool HangOnBack(ACH_Prisoner* Who);
	/** Server: down onto the ground before him; false = nothing hangs there */
	static bool DropFromBack(ACH_Prisoner* Who);

	/** Server: [E] of somebody whose hands or seat belong to a find, or who can take the other side of one; false = nothing of ours */
	static bool HandleInteract(ACH_Prisoner* Prisoner);
	/** Server: the use key; true when the bowling ball was rolled */
	static bool HandleUse(ACH_Prisoner* Prisoner, float Charge);

protected:
	// ---- G-354: a thing with a class of its own ----
	/** Server, every tick, first of all; true = it needs nothing else */
	virtual bool TickOwn(float DeltaSeconds, ACH_Prisoner* Holder) { return false; }
	/** Server: the use key with it in his hands */
	virtual void UseOwn(ACH_Prisoner* Prisoner) {}
	/** What the use key does, for the line below the crosshair */
	virtual const TCHAR* UseWords(const ACH_Prisoner* Prisoner) const { return TEXT(""); }

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Oddity") TObjectPtr<UShapeComponent> Body;
	/** Where a seated prisoner is attached (the toilet) */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Oddity") TObjectPtr<USceneComponent> SeatPoint;
	/** Without collision: every machine draws a held find in the right place */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Oddity") TObjectPtr<UStaticMeshComponent> Visual;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Oddity") TObjectPtr<UStaticMeshComponent> Arms;
	/** G-78, G-118: what is seen in the basket, one for each kind (row of its goods); made when the first one goes in */
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UInstancedStaticMeshComponent>> Heaps;
	/** G-82: of the second level, the third... */
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BasketPieces;
	/** G-103: SecondMesh of the row */
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SecondVisual;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<UStaticMesh> CobMesh;
	/** G-156: the cracks on the model, one mesh for all of them; made with the first one */
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> CrackLines;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<UDataTable> Table;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> HornSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> DrumSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> DrumHitSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> SquealSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> FlushSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> BoomSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundBase> PlopSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<USoundAttenuation> LoudSound;

	UPROPERTY(ReplicatedUsing = OnRep_Row) FName RowName;
	/** G-75: how many stones this piece counts for, or which find it is (row of DT_CaveLuck) */
	static constexpr uint8 NoLuck = 255;
	UPROPERTY(ReplicatedUsing = OnRep_Row) uint8 LootStone = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Row) uint8 LootLuck = NoLuck;
	/** G-89: what this piece of goods is; empty = no goods */
	UPROPERTY(ReplicatedUsing = OnRep_Row) FInventoryItemData Goods;
	/** G-118: what is in the basket, in the order it went in; neighbours of the same kind are one entry. Goods.Quantity is the sum */
	UPROPERTY(ReplicatedUsing = OnRep_Row) TArray<FInventoryItemData> Inside;
	/** G-82: 1..5 */
	UPROPERTY(ReplicatedUsing = OnRep_Row) uint8 BasketLevel = 1;
	/** G-156: cracks, 0..MaxWear */
	UPROPERTY(ReplicatedUsing = OnRep_Wear) uint8 Wear = 0;
	/** Holds the other side */
	UPROPERTY(ReplicatedUsing = OnRep_Wake) TObjectPtr<ACH_Prisoner> Helper;
	UPROPERTY(ReplicatedUsing = OnRep_Wake) TObjectPtr<ACH_Prisoner> Sitter;
	/** G-198: whom it is attached to has it on his back, not in his hands */
	UPROPERTY(ReplicatedUsing = OnRep_Wake) bool bOnBack = false;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Oddity") TObjectPtr<UStaticMesh> BackRopeMesh;
	/** The rope it hangs by, made when it is needed */
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BackRope;
	/** Somebody's lamp shines on the disco ball; G-165: the mine ticks, the teeth are lively */
	UPROPERTY(ReplicatedUsing = OnRep_Wake) bool bLit = false;
	/** G-165, the mine: when it goes off, in the server's world time */
	UPROPERTY(ReplicatedUsing = OnRep_Wake) float BangAt = 0.f;
	/** G-165: the lamp of the mine */
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LampLook;

	UFUNCTION() void OnRep_Row();
	UFUNCTION() void OnRep_Wake();
	UFUNCTION() void OnRep_Wear();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Fx(ECaveOddityFx Fx, FVector_NetQuantize At, float Strength);
	UFUNCTION() void OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);

private:
	enum class EPlace : uint8 { Loose, Resting, Carried };

	// ---- every machine ----
	/** Who has it in his hands */
	ACH_Prisoner* GetHolder() const;
	/** G-198: who has it on his back; and who has it at all */
	ACH_Prisoner* GetBearer() const;
	ACH_Prisoner* GetKeeper() const;
	void ShowOnBack(const ACH_Prisoner& Bearer);
	/** The model is an ordinary one again */
	void EndShowOnBack();
	/** Server, every frame; false = it hangs there no longer */
	bool TickOnBack();
	void ApplyRow();
	/** G-75: the hopper that stands near enough before him to take a piece, full or not; null = none */
	/** G-240, server: true = it is gone */
	bool TickShop();
	void UpdateShop();
	/** G-240, server: the smoke bomb has come down hard: it bursts with the next tick */
	bool bBurst = false;
	/** ... guards have been called to the ringing clock so many times */
	int32 Called = 0;
	static ACaveHopper* HopperInReach(const ACH_Prisoner* Prisoner);
	/** G-265: he carries a find of the mine and looks at the bed of a standing tuktuk */
	static ATuktuk* TuktukForFind(const ACH_Prisoner* Prisoner, FVector& OutAt);
	void ShowMesh(UStaticMesh* Mesh);
	/** G-156: draws the cracks anew, only when their number or the model has changed */
	void ShowWear();
	/** G-156: it is in the air; its speed as this machine knows it */
	bool IsFlying(FVector& OutVelocity) const;
	/** Ticks every frame from now on */
	void Wake();
	void SetTickEvery(float Seconds);
	float WantedTick() const;
	void NoteHolder(ACH_Prisoner* Holder);
	void BindSteps(ACH_Prisoner* Holder);
	void OnStep(bool bLeft);
	void FollowServer(float DeltaSeconds);
	/** Centre and direction of the held find */
	FTransform HeldAt(const ACH_Prisoner* Holder, bool bOwnView) const;
	FVector Centre() const;
	void UpdateVisual(float DeltaSeconds, const ACH_Prisoner* Holder);
	void UpdateLights(float DeltaSeconds);
	void UpdateSeatEye(float DeltaSeconds);
	bool HasSeat() const { return Info.Kind == ECaveOddity::GoldToilet; }
	/** G-78: the hands hold the basket this far above its middle: a little below, where it is narrower, so that no finger goes through the weave */
	double GripLift() const { return IsBasket() ? HalfSize().Z * -0.3 : 0.0; }
	FVector HalfSize() const { return Info.bBall ? FVector(Info.Size.Z * 0.5) : Info.Size * 0.5; }

	// ---- server ----
	static ACaveOddity* Make(UWorld* World, FName Row, uint8 Stone, uint8 Luck, const FVector& Where, const FVector& Toss);
	void ServerTick(float DeltaSeconds, ACH_Prisoner* Holder);
	void TickLoose(float DeltaSeconds);
	void TickResting(float DeltaSeconds);
	void TickBowling();
	void TickDuck();
	void TickGnome(float DeltaSeconds);
	void TickLamp();
	void CallGuards(const ACH_Prisoner* Holder);
	bool IsLookedAt(const ACH_Prisoner* By, const FVector& At, float Range, float HalfAngle, const AActor* AlsoIgnore) const;
	bool FindFloor(FHitResult& OutHit) const;
	void PickUp(ACH_Prisoner* Prisoner);
	void TakeOtherSide(ACH_Prisoner* Prisoner);
	/** Out of the hands and onto the floor before (or beside) the carrier, upright; falls when there is no room.
	 *  G-103: From = somebody who did not carry it (the tool from his belt); bAtFeet = right before him, wherever he looks */
	void PutDown(const ACH_Prisoner* From = nullptr, bool bAtFeet = false);
	/** G-103, server: into the belt of who takes it, and out into his hand */
	void TakeTool(ACH_Prisoner* Who);
	static bool* ToolFlag(const ACH_Prisoner* Prisoner, int32 Slot);
	static FName ToolRow(int32 Slot);
	/** The size of the model; the second mesh counts too */
	FBox MeshBox(const UStaticMesh* Mesh) const;
	void ShowSecondMesh();
	void Release();
	void Loosen(const FVector& Velocity);
	void Rest(UPrimitiveComponent* Floor);
	void Use(ACH_Prisoner* Prisoner, float Charge);
	/** G-156: one crack more, for everybody to hear and to see */
	void CrackOnce(const FVector& At);
	/** G-156: out of his hands as they are, not laid down */
	void LetFall(const ACH_Prisoner* From, const FVector& Velocity);
	/** G-156: from there (his own side of every wall) as far towards To as a piece of this size gets */
	FVector ClearWay(const ACH_Prisoner* Who, const FVector& From, const FVector& To) const;
	/** G-156: Power 0..1; false = there is no room for it before him */
	bool Throw(ACH_Prisoner* Prisoner, float Power);
	void CatchBy(ACH_Prisoner* Prisoner);
	/** G-156: a thrown piece on its way from From to To goes into the basket or the mine cart it hits; true = nothing is left of it */
	bool LandIn(const FVector& From, const FVector& To);
	/** The stone or ore goes into the box of the mine cart; what finds no room stays. false = it was full. Can destroy this */
	bool GoInto(ACaveHopper* Into, ACH_Prisoner* Who);
	/** G-76: the ore he holds goes into his hidden pocket and this piece is gone; stays in his hands when there is no room */
	void Pocket(ACH_Prisoner* Prisoner);

	// ---- G-89 ----
	/** Fill: corn or fish for the basket, from a stalk, the ground or still alive; Rack: where the empty basket goes back to; Scale: AFishScale (G-166); Grinder: ABaitGrinder (G-199) */
	enum class EGoal : uint8 { None, QuotaBox, Station, Bed, Fill, Rack, Scale, Grinder };
	/** What he aims at with this piece in his hands */
	EGoal GoalOf(const ACH_Prisoner* Holder, AActor*& OutActor, FVector* OutPoint = nullptr, FHitResult* OutHit = nullptr) const;
	/** Where the held piece comes to lie when he puts it down now: on what he aims at, on top of what lies there already. Floor stays null when it would tip over there.
	 *  G-103: bAtFeet = one step before him, whatever he aims at */
	bool AimedSpot(const ACH_Prisoner* Holder, FTransform& OutAt, UPrimitiveComponent*& OutFloor, bool bAtFeet = false) const;
	/** What carries a thing that lies on this: the bed itself, or the bed below another piece; null = the ground */
	static UPrimitiveComponent* CarrierOf(UPrimitiveComponent* Floor);
	/** Whatever lies on this piece looks for its floor again */
	void WakeAbove() const;
	/** G-102: it is taken off the tuktuk's bed: what lay on it comes down */
	void LeaveBed() const;
	FText GoodsPrompt(const ACH_Prisoner* Holder) const;
	/** [E] with goods in the hands; false = the thing he aims at takes them itself */
	bool UseGoods(ACH_Prisoner* Holder);
	/** G-163: the use key with a fish in his hands: it is opened with the scalpel (AFishSurgery) */
	void GutFish(ACH_Prisoner* Holder);
	/** G-118: one fish out of the basket in his hands, onto the ground before him */
	void TakeOneOut(ACH_Prisoner* Holder);
	bool IsCornBasket() const { return Info.BasketFor == FName(TEXT("Hay")); }
	/** So many places of the heap in the basket are filled: a full one looks full, whatever its level */
	int32 GetHeapShown() const;
	/** Every machine: what is in the basket */
	void ShowInside();
	/** G-82, every machine: the pieces its levels put on the corn basket */
	void ShowBasketLevel();
	void Blow(ACH_Prisoner* Prisoner);
	void Roll(ACH_Prisoner* Prisoner, float Charge);
	void SitDown(ACH_Prisoner* Prisoner);
	void StandUp(ACH_Prisoner* Prisoner);

	// ---- G-165: junk. CaveOddityJunk.cpp ----
	/** Server: mine, sock and teeth, in the hands or not; true = it has gone off, nothing of it is left */
	bool TickJunk(ACH_Prisoner* Holder);
	void TickSoap();
	void TickDentures(float DeltaSeconds);
	void Explode(bool bInSea);
	/** Server: what is thrown sticks to the first one it hits; true = it is gone */
	bool HitSomebody(const FVector& From, const FVector& To);
	/** Server: it flies onto somebody (FlyOnto); true = it is on him and gone */
	bool ReachTarget(const FVector& At);
	/** The use key: onto whom he looks at from near. Can destroy it */
	void PutOnAimed(ACH_Prisoner* Prisoner);
	/** Every machine that shows something: beeps, lamp, jaw, stench */
	void UpdateJunk();
	double ServerNow() const;
	double NextBeep = 0.0;
	double BeepAt = -100.0;
	// server only
	TWeakObjectPtr<ACH_Prisoner> FlyTarget;
	double PoppedAt = 0.0;
	double QuietAt = 0.0;
	double StunUntil = 0.0;
	double NextStink = 0.0;
	double NextSlip = 0.0;
	/** The teeth: where they run to while nobody is near, and until when they go round what stands in the way */
	double NextTurn = 0.0;
	double DodgeUntil = 0.0;
	float RunYaw = 0.f;

	FCaveOddityRow Info;
	FName AppliedRow;
	uint8 AppliedStone = 0;
	/** G-163: the fish its size was taken from */
	FName AppliedFish;
	float AppliedKg = 0.f;
	/** What lies at each place of the heap (row of its goods) */
	TArray<FName> ShownInside;
	float ShownLift = 0.f;
	/** The mesh on the body's centre */
	FTransform VisualRest;
	bool bVisualMoved = false;
	/** G-156: the cracks that are drawn, and on which model */
	int32 ShownWear = 0;
	TWeakObjectPtr<UStaticMesh> ShownWearOn;
	/** G-102, every machine: the model slides from where it was seen to its new place on the bed; from the bed */
	FTransform GlideFrom;
	double GlideSince = -1.0;
	bool bGlideDown = false;
	FTransform SeenAt() const;
	void Glide(const FTransform& SeenBefore, bool bDown);

	TWeakObjectPtr<ACH_Prisoner> LastHolder;
	bool bHadHolder = false;
	TWeakObjectPtr<URYCharacterAnimInstance> StepAnim;
	FDelegateHandle StepHandle;
	FRYSpring Squash;
	float Spin = 0.f;
	float Glow = 0.f;
	UPROPERTY(Transient) TArray<TObjectPtr<USpotLightComponent>> Lights;
	/** Whose camera went down to the seat on this machine */
	TWeakObjectPtr<ACH_Prisoner> LowEye;
	double AwakeUntil = 0.0;
	/** Who threw it last; on a client only its own prisoner */
	TWeakObjectPtr<const ACH_Prisoner> Thrower;
	double ThrownAt = -100.0;

	// clients: the last movement the server sent
	FVector NetLocation = FVector::ZeroVector;
	FVector NetVelocity = FVector::ZeroVector;
	FQuat NetRotation = FQuat::Identity;
	double NetTime = -1.0;

	// server only
	EPlace Place = EPlace::Loose;
	/** Last dry place it lay still at */
	FVector SafeSpot = FVector::ZeroVector;
	FVector HolderSpot = FVector::ZeroVector;
	float HolderYaw = 0.f;
	double HeldSince = 0.0;
	double LooseSince = 0.0;
	float StillFor = 0.f;
	double NextFloorCheck = 0.0;
	int32 FloorMissing = 0;
	FVector CarrierUp = FVector::UpVector;
	double NextInteract = 0.0;
	double NextUse = 0.0;
	double NextAlarm = 0.0;
	double NextThud = 0.0;
	double HeardThrow = -200.0; // G-171: this throw (ThrownAt) has been heard
	double NextLampCheck = 0.0;
	double LitUntil = 0.0;
	bool bTrodden = false;
	/** G-156: somebody has had it in his hands; before that no hit counts */
	bool bHandled = false;
	/** G-236: its last holder has thrown it or let it go himself, and it has not come to rest since: the sea keeps it */
	bool bLetGo = false;
	/** G-236: it goes under and is gone in a moment */
	bool bSunk = false;
	/** Server: the sea takes it now, if it is in deep water and may be lost (true: it is sinking) */
	bool Sink();
	/** In water so shallow that one can stand there and pick it up */
	bool IsInShallows() const;
	/** Its holder lets it go himself: at the edge of a pier it falls into the sea before him and is not laid down behind his back */
	void LetGo(const ACH_Prisoner* Who);
	/** G-156: thrown and not come to rest yet: it can land in a basket */
	bool bThrown = false;
	FVector FlewFrom = FVector::ZeroVector;
	double NextCrack = 0.0;
	/** G-156: whose noise it is when it breaks */
	TWeakObjectPtr<ACH_Prisoner> LastHands;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> KnockedAt;
};

/** The same with a round body: disco ball and bowling ball */
UCLASS()
class ROCKETYARD_API ACaveOddityBall : public ACaveOddity
{
	GENERATED_BODY()

public:
	ACaveOddityBall(const FObjectInitializer& ObjectInitializer);
};
