// Rocket Yard - G-43: a mine that is another one every day. The server keeps the day's seed; every machine works the same
// mine out of it (FDailyCaveLayout).
// G-52: one simple corridor is open, everything else is soil that is dug away. One rule: brown soil is dug and light, cracked
// stones are broken, the black rock never. The server decides every blow and keeps one bit per place where the pick bit;
// all machines cut the same tunnels out of those bits, also somebody who joins later.
// The kinds of day (DT_CaveDays) come round in the order of the table.
#pragma once

#include "CoreMinimal.h"
#include <atomic>
#include "GameFramework/Actor.h"
#include "Engine/DataTable.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "ProceduralMeshComponent.h"
#include "Cave/CaveGasLeak.h"
#include "WorkStations/DailyCaveLayout.h"
#include "WorkStations/RockVein.h"
#include "DailyCave.generated.h"

class ACaveHopper;
class ACaveOddity;
class ABrakeCart;
class ACH_Prisoner;
class UCOMP_PrisonerStash;
class APC_PrisonerController;
class UDataTable;
class UInstancedStaticMeshComponent;
class UAudioComponent;
class ULocalFogVolumeComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UPostProcessComponent;
class UProceduralMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** Tuning of the daily cave (DT_DailyCave, row "Default") */
USTRUCT(BlueprintType)
struct FDailyCaveRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Pickaxe blows by size; G-157: for medium and large ones a blow on the vein counts several */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 SmallHits = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 MediumHits = 5;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 LargeHits = 12;
	/** G-157: so near its middle (cm) a blow is on the vein, and it counts so many */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float VeinReach = 22.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 VeinBlows = 3;
	/** G-157: two prisoners at one stone: a blow so soon after the other's counts one more (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float PairSeconds = 1.2f;
	/** G-157: with this part of the work done on veins the find comes out whole, else it has a crack */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float CleanShare = 0.6f;
	/** G-228: a stone with crystals: blows it takes, how near its middle (cm) a blow is in the glowing crack, and how near the middle of a nest it meets the crystals (for a nest of scale 1) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 GemHits = 16;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float GemVeinReach = 17.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float GemReach = 16.f;
	/** G-228: the headlamp makes a crystal flash from so far away (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float GlintReach = 1100.f;
	/** One or two players need only this part of the blows */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float FewPlayersHitFactor = 0.7f;
	/** Stone every rock gives, by size */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 SmallStone = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 MediumStone = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 LargeStone = 4;
	/** G-227: where the middle and the deep part of the mine begin (part of the way from the elevator to the far end) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Depth") float MiddleFrom = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Depth") float DeepFrom = 0.65f;
	/** All stones of the entrance together give at most this part of the day's stone quota */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Depth") float EntranceQuota = 0.35f;
	/** In hidden rooms full of stones finds are so much more likely */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Depth") float RichRoom = 2.f;
	/** How long the broken rock trembles before it gives out what was in it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float RevealSeconds = 0.35f;
	/** G-52: how far a blow gets into the soil (part of the pick's reach, FCaveTeamRow::DigRadius) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dig") float DigBite = 0.6f;
	/** G-66: the lanterns of the mine, candela and how far they reach (cm): weak on purpose, the headlamp is what one sees by */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light") float LampLight = 7.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light") float LampReach = 640.f;
	/** The glow of an open gas vent, candela */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light") float VentLight = 9.f;
	/** G-69: in the mine the eye does not adapt, or the lamp's light would swell and fade with every wall one walks past.
	 *  It is set to this scene brightness: higher = darker picture */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Light") float EyeSetTo = 2.f;
	/** G-83: the vacuum takes a bite every so many seconds, so much wider than the prisoner's own pick digs (cm, steps of DigCell), out to this distance from the eyes */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vacuum") float VacuumEvery = 0.27f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vacuum") float VacuumWider = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vacuum") float VacuumReach = 320.f;
	/** The nearer a hidden place, the hollower the blow sounds; from this distance on (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dig") float HollowHearing = 400.f;
	/** Soil beyond the entrance gives one stone per so many square metres, until the day's quota has come out */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Reward") float SoilPerStone = 10.f;
	/** G-227: the big prize, it stands in the hidden last room at the very bottom */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Reward") FName LastPrize = TEXT("GoldToilet");
	/** G-229: a gas pocket that is struck open leaks: the cloud spreads so far from the hole (cm) in so many seconds, streams for so long, then thins out (FCaveGasLeak) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasReach = 600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasGrowSeconds = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasLeakSeconds = 30.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasFadeSeconds = 10.f;
	/** Before that: so near a closed pocket (cm from its wall) one hears it hiss and sees a thin wisp come out of the soil */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasSeepReach = 480.f;
	/** Yellow-green gas: thin voice, quick body */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float QuickGasSemitones = 7.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float QuickGasPace = 1.4f;
	/** Purple gas: deep voice, slow body */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float HeavyGasSemitones = -7.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float HeavyGasPace = 0.6f;
	/** How long both last after the last breath of it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasEffectSeconds = 40.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tremor") float TremorSeconds = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tremor") int32 StonesPerTremor = 4;
	/** G-45: speed one prisoner pushes the cart with (cm/s), and the part of it every further one adds */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartPushSpeed = 95.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartPushMore = 0.55f;
	/** One or two players push this much faster */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float FewPlayersPushFactor = 1.4f;
	/** Speed lost per second by rolling, and with the brake held (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartRolling = 14.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartBrake = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartMaxSpeed = 900.f;
	/** The buffer in the elevator pushes the cart out this fast when the brake is let go */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartSpring = 170.f;
	/** Speed * speed / radius of a bend that still holds the rails; above it the cart tips over */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartGrip = 480.f;
	/** Part of the load that falls out then */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float TipSpill = 0.4f;
	/** Pieces of stone the hopper holds; a find takes the room of two */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") int32 CartCapacity = 40;
	/** G-75: the most stones in one piece that lies on the floor; the soil waits until it has that many */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") int32 PieceStone = 4;
	/** G-75: a piece in the hands goes into the hopper when that is this near before the carrier (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float LoadReach = 150.f;
	/** The hopper's load is worth this much more than the same things from a pocket */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float CartValueFactor = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cart") float LiftSpeed = 210.f;
};

/** One kind of day (DT_CaveDays); the rows take turns from top to bottom */
USTRUCT(BlueprintType)
struct FCaveDayRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FString DisplayName;
	/** Told to everybody when the day begins */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FString Notice;
	/** Hidden rooms in the order they are taken (a small team gets the first ones): Loot, Old, QuickGas, HeavyGas */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FString HiddenRooms = TEXT("Loot,Old,QuickGas,Loot");
	/** Closed corridors in the soil */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 ClosedWays = 1;
	/** They have old rails and a cart that was left there */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") bool bOldRails = false;
	/** Stones in the soil for four prisoners (FCaveTeamRow::Stones changes it) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 BuriedRocks = 40;
	/** 0 = the ground keeps still */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float TremorEverySeconds = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 LooseStones = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float TimberEveryCm = 700.f;
	/** Lanterns with more blue than red in their light also get a blue flame */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FLinearColor LampColor = FLinearColor(1.f, 0.62f, 0.3f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FLinearColor WallTint = FLinearColor(0.55f, 0.55f, 0.6f);
};

/** G-52: how big the day's mine is for so many prisoners (DT_CaveTeam); enough for one day, the rest is theirs to win */
USTRUCT(BlueprintType)
struct FCaveTeamRow : public FTableRowBase
{
	GENERATED_BODY()

	/** For so many prisoners and more, up to the next row */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") int32 Players = 1;
	/** G-66: the main corridor from the elevator to its far end (cm): what the cart is for */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") float LineLength = 6600.f;
	/** G-66: depth of the soil on both sides of the corridor (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") float SoilDepth = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") int32 HiddenRooms = 4;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") int32 MostClosedWays = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") float Stones = 1.f;
	/** Absurd finds that wait in the soil */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") int32 BuriedFinds = 2;
	/** Half the width of what one blow takes out (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Team") float DigRadius = 56.f;
};

/** What can be in a rock besides stone (DT_CaveLuck); what is left to 100 percent is only stone */
USTRUCT(BlueprintType)
struct FCaveLuckRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FString DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FName ItemId;
	/** Percent of the stones, by the part of the mine they are in (G-227). At the entrance only small stones ever hold something */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float ChanceEntrance = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float ChanceMiddle = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float ChanceDeep = 0.f;
	/** A crystal: only in medium and large stones deep in, and it has to be peeled out */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") bool bPeel = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") EItemCategory Category = EItemCategory::Contraband;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") int32 BaseValue = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FLinearColor Color = FLinearColor::White;
	/** G-76: what it looks like on the floor, in the hands and on the heap of the cart; origin in the middle */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") TObjectPtr<UStaticMesh> Mesh = nullptr;
	/** G-228: how its bed looks on the stone. A crystal: a nest of points (it brings its own material). Metal: the material of the strips */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") TObjectPtr<UStaticMesh> Nest = nullptr;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") TObjectPtr<UMaterialInterface> Strips = nullptr;
	/** Everybody in the cave hears of it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") bool bTellEverybody = false;
};

/** G-229: a pocket that has been struck open */
USTRUCT()
struct FCaveLeak
{
	GENERATED_BODY()

	/** Index of the hidden place */
	UPROPERTY() uint8 Place = 0;
	/** The hole (the mine's own coordinates) and the way the gas streams out of it */
	UPROPERTY() FVector_NetQuantize At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	/** Server time it began */
	UPROPERTY() float Start = 0.f;
};

/** Everything the server tells about the cave; the rest follows from the seed */
USTRUCT()
struct FDailyCaveState
{
	GENERATED_BODY()

	UPROPERTY() int32 Day = 0;
	UPROPERTY() int32 Seed = 0;
	/** G-52: the mine is made for so many prisoners */
	UPROPERTY() uint8 Team = 4;
	/** G-227: the most stone the entrance may hold; it depends on the server's quota, and the plan depends on it */
	UPROPERTY() int32 EntranceStone = 0;
	/** One bit per place of a 25 cm grid over the soil: the pick bit there. About eight bytes go out per blow. */
	UPROPERTY() TArray<uint32> Digs;
	/** One bit per rock */
	UPROPERTY() TArray<uint8> Broken;
	/** One bit per rock: loose stones that have come down */
	UPROPERTY() TArray<uint8> Fallen;
	/** G-157: one byte per rock: the blows it has taken */
	UPROPERTY() TArray<uint8> Cracks;
	/** G-157: one byte per rock: where its vein is (slot of FRockShape + 1); 0 = none, also while it is buried */
	UPROPERTY() TArray<uint8> Veins;
	/** G-228: one byte per rock: blows its nests of crystals have taken, two bits each */
	UPROPERTY() TArray<uint8> Gems;
	/** One bit per cart: already searched */
	UPROPERTY() uint8 Searched = 0;
	/** G-229: in the order they were opened */
	UPROPERTY() TArray<FCaveLeak> Leaks;
	/** Server time the last tremor began (0 = none yet) */
	UPROPERTY() float TremorStart = 0.f;
};

/** G-45: the elevator. It keeps running when a new day begins. */
USTRUCT()
struct FCaveWorks
{
	GENERATED_BODY()

	/** Where the cage is or is going to, and the server time it set out */
	UPROPERTY() bool bUp = true;
	UPROPERTY() float LiftStart = -1000.f;
};

UCLASS(Blueprintable)
class ROCKETYARD_API ADailyCave : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

	friend class ARockDrill;

public:
	ADailyCave();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [E]: search a cart, or (trial map) the elevator that skips to the next day's cave */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override { return FText::GetEmpty(); }
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	FText GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const;

	/** Server: a pickaxe blow on some part of the cave (the tools component traced it) */
	void HandlePickaxeHit(ACH_Prisoner* Miner, const UPrimitiveComponent* HitComp, int32 HitItem, const FVector& HitWorldLoc);

	/** G-157: where the vein of this stone is now and which way is straight out of it (level, world); false = small, broken or still in the soil */
	bool GetVein(int32 Rock, FVector& OutSpot, FVector& OutWay) const;

	/** G-228: a nest of crystals on this stone: middle of it, which way it looks, and how often it has been struck; false = there is none */
	bool GetNest(int32 Rock, int32 Nest, FVector& OutSpot, FVector& OutWay, int32& OutStruck) const;
	bool HasCrystals(int32 Rock) const;

	/** G-229: how gas behaves here, and the pockets that have been opened today */
	FCaveGasLeak GasRules() const;
	const TArray<FCaveLeak>& GetLeaks() const { return State.Leaks; }

	/** Where somebody who fainted in the cave wakes up */
	FVector GetHallWakeLocation() const;

	static ADailyCave* Get(const UWorld* World);
	/** Below ground, in the shaft or on the upper station; bOutsideHall = only what changes from day to day */
	bool IsInCave(const FVector& WorldLoc, bool bOutsideHall) const;
	/** G-174: this world has a mine and the thing stands outside of it (the volcano's hall, the crystal room, the way to the rocket) */
	static bool IsAboveMine(const AActor* Thing);

	// ---- G-45: for the cart and its hopper ----
	const FDailyCaveLayout* GetPlan() const { return Layout.Get(); }
	const FDailyCaveRow& GetSettings() const { return Settings(); }
	/** What the tables say about a day's mine. Entrance = FDailyCaveState::EntranceStone; < 0 = what a usual quota of this team gives */
	FDailyCaveOrder OrderFor(int32 Day, int32 Seed, int32 Team, int32 Entrance = -1) const;

	/** G-83, server: one bite of the soil vacuum where its own trace has hit; false = there is no soil to take */
	bool ServerSuck(ACH_Prisoner* Miner, const UPrimitiveComponent* HitComp, const FVector& HitWorldLoc);
	/** G-83, any machine: is there still soil where somebody who looks along Way has hit the cave (for the looks only) */
	bool IsSoil(const UPrimitiveComponent* HitComp, const FVector& HitWorldLoc, const FVector& Way) const;
	/** 0 = solid all around .. 1 = a hidden place is right behind this */
	float HollowNear(const FVector& WorldLoc) const;
	/** Height of the cage over the hall's floor */
	float GetLiftZ() const;
	bool IsLiftDown() const { return GetLiftZ() < 1.f; }
	bool IsLiftMoving() const;
	UStaticMeshComponent* GetCage() const { return CageMesh; }
	/** G-265, server: the hopper is emptied at the quota stand outside; its load goes into the shared vault. G-80: of the stone only what the quota still asks for.
	 *  Returns the coins. Who may do it and how near the hopper is: AQuotaDropoffActor, ACaveHopper::UseWhileCarried */
	int32 TipOut(ACaveHopper* Hopper, ACH_Prisoner* Who, const FVector& Where);
	/** G-80, server: a saved game's load of the cart; may come before the cart is there */
	void LoadCart(int32 Stone, const TArray<uint8>& Finds, const TArray<uint8>& Wear = TArray<uint8>());
	void TellCave(const FString& Text, ENotifySeverity Severity) const;
	ACaveHopper* GetHopper() const;
	ABrakeCart* GetCart() const { return MineCart; }
	/** G-75, server: stone (in pieces of PieceStone) and one find (row of DT_CaveLuck, 255 = none) fall to the floor; SafeSpot = where a lost piece comes back to. Returns the find */
	ACaveOddity* DropPieces(const FVector& Where, const FVector& Toss, const FVector& SafeSpot, int32 Stone, uint8 Luck);
	/** G-354, server: what was in a hard stone, falling out before it; no part of the day's ordinary stones */
	void DropHardStone(const FTransform& Stone, ACH_Prisoner* Who, int32 Count, int32 Finds);
	int32 NumFinds() const { return LuckRows().Num(); }
	FInventoryItemData MakeStone(int32 Count) const;
	bool MakeFind(uint8 Luck, FInventoryItemData& Out) const;
	FLinearColor GetFindColor(uint8 Luck) const;
	/** G-76: the model of a find; null without one in the table. Needs no mine in the world: a client can ask before it has arrived */
	static UStaticMesh* GetFindMesh(uint8 Luck);
	/** Stone or finds of the cave in somebody's pockets */
	bool HasCaveLoot(const UCOMP_PrisonerStash* Stash) const;

	// ---- G-52: absurd finds are sold; G-265: at the quota stand outside, not in the mine any more ----
	/** He stands at the quota stand and looks at it */
	static bool IsAtQuotaStand(const ACH_Prisoner* Who);
	/** Server: pays the find into the shared vault */
	void SellOddity(ACaveOddity* What, ACH_Prisoner* Who);

	/** Trial map: [E] on the elevator's cage goes on to the next day's cave */
	UPROPERTY(EditAnywhere, Category = "RocketYard|DailyCave") bool bElevatorSkipsDay = false;
	/** G-46: the upper station stands in a room of the map (the volcano's hall): no rock of its own round it, a winch over the shaft */
	UPROPERTY(EditAnywhere, Category = "RocketYard|DailyCave") bool bStationInRoom = false;

	/** Builds a day's cave in an editor world (no play session) for pictures */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_BuildForEditorPicture(int32 Day, int32 Seed, int32 Team = 4);
	/** Editor picture: digs a tunnel along a line (the mine's own coordinates); returns the milliseconds one chunk took on average to be shaped and shown again */
	/** G-72: width of the soil one blow takes out at the first pick level (cm) */
	float GetFirstDigWidth() const;
	/** G-72: digs straight ahead with a pick of this level until the soil has gone back so far; "blows / soil cells / width of the tunnel in cm" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_Tunnel(int32 Level, const FVector& From, const FVector& Way, float Length);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_DigLine(const TArray<FVector>& Line);
	/** G-83: digs in real time for so many seconds, every Every seconds one bite, and says what that costs the game thread per frame */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_DigCost(int32 Level, const FVector& From, const FVector& Way, float Seconds, float Every);
	/** Editor picture: a rock at the moment it shows what is in it (Luck = row of DT_CaveLuck), or loose stones on the floor */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_ShowReveal(int32 Rock, int32 Luck);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_DropLooseStones();
	/** G-228, picture on the host: five stones side by side on the corridor's floor (the mine's own coordinates): plain and every row of DT_CaveLuck */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_LineUpBeds(const FVector& Middle, const FVector& Right, float Yaw, int32 Size);
	/** G-229: digs a tunnel from the corridor to the closed gas pocket nearest to the miner, until gas streams out; the hole in the world, zero = there is none */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FVector Debug_StrikeGas(ACH_Prisoner* Miner, FVector& OutWay);
	/** G-228: real blows on the stone with crystals nearest to the miner: into the glowing crack, or onto the crystals; what came of it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_Peel(ACH_Prisoner* Miner, int32 Blows, bool bOnCrystal);
	/** G-157, editor picture: the cracks on every stone with a vein within Around of this place (the mine's own coordinates) after so many blows, the last one on the vein; "size x y z outx outy" per stone, the vein in the world */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") TArray<FString> Debug_ShowVeins(const FVector& Near, float Around, int32 Blows);
	/** Editor picture: cage up or down, cart so far along the track, tipped to a side (-1, 0, 1), hopper place (EHopperPlace), load */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_ShowCart(bool bLiftUp, float Along, int32 Tipped, int32 HopperPlace, int32 Stone, int32 Finds);
	/** G-75, tests: breaks the nearest rock with real blows; the pieces, the hopper's load and the bags as text; many pieces at once */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") bool Debug_BreakRock(ACH_Prisoner* Miner);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_LootState() const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_DropPieces(FVector Where, int32 Pieces, int32 Stone, int32 Luck);
	/** The plan of a day as text, for a drawn map; builds nothing. Day 0 = the mine that stands here now */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_PlanAsJson(int32 Day, int32 Seed, int32 Team = 4) const;

	static constexpr int32 MaxCarts = 6;
	static constexpr int32 MaxFogs = 8;
	/** Clouds at one time: two fogs each */
	static constexpr int32 MaxLeaks = MaxFogs / 2;
	static constexpr int32 BillowsEach = 7;
	static constexpr int32 NumRockMeshes = 6;
	/** G-52: grid of the places where the pick bites */
	static constexpr float DigCell = 25.f;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> CageMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UPointLightComponent> CageLight;
	/** G-69: the steady eye (FDailyCaveRow::EyeSetTo); on this screen only while its own camera is in the cave */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UPostProcessComponent> SteadyEye;
	/** 0 = in the cage, 1 = in the hall, 2 = at the station */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UStaticMeshComponent>> LeverMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> DeckMesh;
	UPROPERTY(Replicated) FCaveWorks Works;
	UPROPERTY(Replicated) TObjectPtr<ABrakeCart> MineCart;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> CableMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> WinchMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> PulleyMesh;
	/** Foot of the winch over the station's floor, and its axle over the foot */
	static constexpr float WinchFoot = 466.f;
	static constexpr float WinchAxle = 235.f;
	/** The rope ends in the socket over the cage, so high over its floor (SM_CaveCage) */
	static constexpr float CageSocket = 445.f;
	float ShownRopeAt = -1.f;
	void ShowRope(float LiftZ);
	/** Breakable rocks: size * 2 + variant */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UInstancedStaticMeshComponent>> RockMeshes;
	/** By ECaveProp */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UInstancedStaticMeshComponent>> PropMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UStaticMeshComponent>> CartMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<ULocalFogVolumeComponent>> GasFogs;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> Chunks;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> CaveLights;
	/** G-227: made in play, not in the constructor: a placed mine of an older map has no such component. Null until the first day is shown */
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> WallLanternMeshes;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> OldFlame;
	/** G-228: strips of metal by shape of stone and row of DT_CaveLuck, nests of crystals by row; made when the first one is needed */
	UPROPERTY(Transient) TMap<int32, TObjectPtr<UInstancedStaticMeshComponent>> BedMeshes;
	UPROPERTY(Transient) TMap<int32, TObjectPtr<UMaterialInstanceDynamic>> GemVeins;
	/** G-229: by slot of the leak: the jet out of the hole and its hiss */
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> GasJets;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> GasJetLooks;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> GasHisses;
	/** The rolling billows of each cloud (BillowsEach a slot), one look a slot */
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> GasBillows;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> GasBillowLooks;
	/** The wisp that comes out of the soil in front of a closed pocket: the same jet, small and faint */
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SeepJet;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SeepLook;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WallLook;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BlueFlame;
	/** Glow in the two kinds of vents */
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> QuickGlow;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HeavyGlow;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> SettingsTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> DaysTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> LuckTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> TeamTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> SoilChipMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> CartAsset;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> ChestAsset;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> OpenChestAsset;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> WallMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> RockMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> FlameMaterial;
	/** G-157: glows where the cracks' vertex colour is red */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> CrackMaterial;
	/** G-228: the vein of a stone with crystals, in their colour; strips of metal by shape of stone; sounds of the crystals */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> GemVeinMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UStaticMesh>> StripAssets;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> GlintSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> GemCrackSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> GemPeelSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> GasJetMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> GasBillowMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> GasBillowMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> GasLeakSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> ShardsMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> WallLanternAsset;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> PickSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> BreakSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> BellSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> WinchSound;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> WinchAudio; // the winch while the cage travels

	UPROPERTY(ReplicatedUsing = OnRep_State) FDailyCaveState State;
	UFUNCTION() void OnRep_State();

	/** A blow on a rock; Left = blows it still takes (255 = not a rock) */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Blow(FVector_NetQuantize Loc, uint8 Left);
	/** G-157: a blow on a stone with a vein. Loc = on the drawn stone, How = EStoneBlow bits, Vein = the slot + 1 it was struck at or missed */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_StoneBlow(ACH_Prisoner* Who, int32 Rock, FVector_NetQuantize Loc, uint8 How, uint8 Vein);
	/** G-52: a blow took soil away: clods, dust, and the hollow sound that every machine works out by itself */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Dig(FVector_NetQuantize Loc);
	/** A prize falls out of the soil */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Prize(FVector_NetQuantize Loc, bool bLast);
	/** The last blow: the rock trembles in the colour of what is in it (NoFind = only stone), then it falls apart */
	UFUNCTION(NetMulticast, Reliable) void Multicast_Reveal(int32 Seed, int32 Rock, uint8 Luck);
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bell();
	/** The load has gone into the vault */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Paid(FVector_NetQuantize Where);

	static constexpr uint8 NoFind = 255;

private:
	struct FChunkShape
	{
		TArray<FVector> Vertices;
		TArray<int32> Triangles;
		TArray<FVector> Normals;
		TArray<FVector2D> UVs;
		TArray<FColor> Colors;
		TArray<FProcMeshTangent> Tangents;
	};
	/** A rock on its way: falling from the ceiling, trembling before it gives out its find, or shards left on the floor */
	struct FMovingRock
	{
		enum class EKind : uint8 { Falling, Reveal, Shards } Kind = EKind::Falling;
		int32 Rock = INDEX_NONE;
		uint8 Luck = NoFind;
		float Age = 0.f;
		FTransform At;
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		TWeakObjectPtr<UMaterialInstanceDynamic> Look;
		TWeakObjectPtr<UPointLightComponent> Light;
		/** G-228: its bed trembles with it */
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Bed;
	};

	// ---- G-157: veins ----
	struct EStoneBlow { enum : uint8 { OnVein = 1, Pair = 2, OneLeft = 4, OnCrystal = 8 }; };
	/** What a stone's breaking says about its find */
	enum class EBreak : uint8 { Plain, Clean, Rough };
	/** Null for small stones */
	const FRockShape* ShapeOf(int32 Rock) const;
	int32 VeinOf(int32 Rock) const { return State.Veins.IsValidIndex(Rock) ? State.Veins[Rock] - 1 : INDEX_NONE; }
	int32 VeinSeed(int32 Rock, int32 Slot) const;
	/** The cracks this screen shows on one stone near its player */
	struct FCrackedStone
	{
		int32 Rock = INDEX_NONE;
		int32 Vein = INDEX_NONE;
		/** Just struck: it is dark until the server's next one arrives */
		int32 Struck = INDEX_NONE;
		double StruckUntil = 0.0;
		double VeinBorn = -100.0;
		double MarkBorn = -100.0;
		bool bDraw = true;
		TWeakObjectPtr<UProceduralMeshComponent> Mesh;
	};
	TArray<FCrackedStone> CrackedStones;
	/** Dark cracks by rock: what this machine has seen of the blows */
	TMap<int32, TArray<FRockMark>> StoneMarks;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> CrackMeshes;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrackGlow;
	double NextCrackLook = 0.0;
	void TickCracks();
	/** Which stones have cracks to show from here (the mine's own coordinates) */
	void LookForCracks(const FVector& Eye, float Around);
	void DrawCracks(FCrackedStone& Stone);
	void HideCracks(int32 Rock);
	void HideAllCracks();

	// ---- G-228: beds ----
	/** Slots of the nests by rock; follow from the plan */
	TMap<int32, TArray<int32>> Nests;
	void PlanNests();
	/** Middle of the crystals, in the stone's own space */
	FVector NestSpot(int32 Rock, int32 Slot) const;
	/** In the mine's own coordinates */
	FTransform NestTransform(int32 Rock, int32 Slot) const;
	float NestScale(int32 Rock) const;
	int32 StruckNest(int32 Rock, int32 Nest) const { return State.Gems.IsValidIndex(Rock) ? (State.Gems[Rock] >> (2 * Nest)) & 3 : 0; }
	FLinearColor BedColor(int32 Rock) const;
	/** Stones that stand there on this machine; ShowBeds() dresses them */
	TSet<int32> StandingRocks;
	TArray<uint8> ShownGems;
	bool bBedsDirty = false;
	void ShowBeds();
	/** The headlamp meets crystals: they flash and ring, only for whoever wears it */
	void TickGlints();
	double NextGlintLook = 0.0;
	TMap<int32, double> GlintedAt;

	// ---- tables ----
	const FDailyCaveRow& Settings() const;
	const FCaveDayRow& DayRow(int32 Day) const;
	const FCaveTeamRow& TeamRow(int32 Players) const;
	const TArray<const FCaveLuckRow*>& LuckRows() const;

	// ---- building (every machine) ----
	/** bAtOnce: the whole cave is solid when this returns; otherwise the chunks follow over the next frames */
	void Build(bool bAtOnce);
	static void ShapeChunk(const FDailyCaveLayout& Plan, int32 Index, const TArray<FCaveDig>& Digs, FChunkShape& Out);
	void ShowChunk(int32 Index, const FChunkShape& Shape, bool bAsync);
	void ShowDay();
	void ShowChanges();
	void ShowLights();
	void ShowCarts();

	// ---- G-52: digging (every machine) ----
	/** Takes over the bits this machine has not cut yet; bNow = in play: with new meshes and effects */
	void ApplyDigs(bool bNow);
	void AddDig(const FCaveDig& Dig, bool bNow);
	/** From = where the pick has come through */
	void OpenPlace(int32 Place, const FVector2D& From, bool bNow);
	void TickDigs();
	void TickGas(float Time);
	/** G-229: hiss and a wisp of colour where a closed pocket is near */
	void TickSeep(float Time);
	/** 0 = solid, 1 = a hidden place right behind the wall; OutTo = towards it */
	float Hollow(const FVector2D& At, FVector2D* OutTo = nullptr) const;
	FIntPoint DigGrid() const;
	FVector2D DigPoint(int32 Index) const;
	/** Digs that matter to each chunk */
	TArray<TArray<FCaveDig>> ChunkDigs;
	TArray<uint32> ShownDigs;
	/** Time each hidden place was opened; < -1e5 = closed */
	TArray<float> OpenedAt;
	bool IsOpen(int32 Place) const { return OpenedAt.IsValidIndex(Place) && OpenedAt[Place] > -1.0e5f; }
	TSet<int32> DirtyChunks;
	/** A chunk that is worked out again on another thread; only read here once bDone is set */
	struct FDigJob
	{
		int32 Chunk = 0;
		FChunkShape Shape;
		std::atomic<bool> bDone{ false };
	};
	TArray<TSharedPtr<FDigJob>> DigJobs;
	void AddRock(int32 Rock);
	void RemoveRock(int32 Rock);
	FTransform RockTransform(int32 Rock) const;
	UStaticMeshComponent* MakeLooseMesh(UStaticMesh* Mesh, const FTransform& At);
	void StartReveal(int32 Rock, uint8 Luck);
	void TickMoving(float DeltaSeconds);
	void TickTremor(float Time);
	void TickWorks(float Time);
	bool IsTrembling(float Time) const;

	// ---- server ----
	void NewDay(int32 Day, bool bQuiet = false);
	int32 PlayersNow() const;
	/** The pick met the soil or the black rock */
	void ServerDig(ACH_Prisoner* Miner, const FVector& HitWorld);
	/** Takes these places out and gives what was in them */
	void TakeOut(ACH_Prisoner* Miner, const TArray<int32>& Cells, const FVector& HitWorld);
	void CountSoil();
	/** Cells of the soil within a circle that are still there; bTake = they are gone now */
	int32 SoilIn(const FVector2D& At, float Radius, bool bTake);
	int32 SoilCount(const FVector2D& At, float Radius) const;
	/** The pick has bitten within Radius of this place */
	bool IsDug(const FVector2D& At, float Radius) const;
	/** G-157: no rock and no soil there (any more), and Room cm to the next wall */
	bool IsOpenGround(const FVector2D& At, float Room) const;
	/** G-157: the slot a stone's vein opens at: one can stand before it and strike it. Last = where it was. INDEX_NONE = nowhere yet */
	int32 FindVein(int32 Rock, int32 Stage, int32 Last, const ACH_Prisoner* Miner) const;
	/** G-157: gives a vein to the stones that have come to light within Reach of these places (none = everywhere) */
	void ServerVeins(TConstArrayView<FVector2D> Near, float Reach);
	/** G-157: where a guard goes who hears this miner: he cannot walk into the side tunnels, so onto the track */
	FVector NoisePlace(const ACH_Prisoner* Miner) const;
	/** Cells one blow marks as dug: the place ahead of the pick and, with a wide pick, one on each side of it. Empty = nothing to dig there */
	TArray<int32> BlowCells(const FVector2D& Hit, const FVector2D& Way, float Wider) const;
	/** After every loss of soil: stone for the quota, finds in the ground */
	void ServerRewards(ACH_Prisoner* Miner, const TArray<FVector2D>& Places);
	/** G-227, server: what the hidden last room was made for */
	void PutLastPrize(int32 Place);
	int32 StoneQuota() const;
	int32 EntranceStoneFor(int32 Quota) const;
	void ServerStep();
	void ServerGas();
	void ServerTremor(float Time);
	void ServerLift();
	void PullLever(AController* Who);
	void BringEverybodyToHall();
	/** G-354: the day's hard stones, and the drill back in the first bay */
	void PutHardStones();
	/** For a cart or a chest: by the odds of the part of the mine it stands in, never a crystal */
	uint8 DrawLuck(const FVector2D& At) const;
	/** G-75: what came out falls to the floor at Where; nothing goes into the cart or a bag by itself */
	void DropFind(TWeakObjectPtr<ACH_Prisoner> Miner, FVector Where, int32 Stone, uint8 Luck, bool bFromSoil, EBreak How = EBreak::Plain, int32 Wear = 0);
	void SearchCart(int32 Cart, APC_PrisonerController* PC);
	void Changed();
	float Now() const;
	const UPrimitiveComponent* TraceAimed(const AController* Interactor) const;

	static bool Bit(const TArray<uint8>& Bits, int32 i) { return Bits.IsValidIndex(i / 8) && (Bits[i / 8] & (1 << (i % 8))) != 0; }
	static void SetBit(TArray<uint8>& Bits, int32 i)
	{
		if (Bits.IsValidIndex(i / 8))
		{
			Bits[i / 8] |= static_cast<uint8>(1 << (i % 8));
		}
	}

	TSharedPtr<FDailyCaveLayout> Layout;
	int32 BuiltDay = 0;
	int32 BuiltSeed = 0;
	int32 BuiltTeam = 0;
	int32 BuiltEntrance = 0;
	/** Chunks worked out but not shown yet */
	TArray<TPair<int32, TSharedPtr<FChunkShape>>> Waiting;
	/** The shapes of a new day, worked out on other threads; only read here once bDone is set */
	struct FShaping
	{
		TArray<TSharedPtr<FChunkShape>> Shapes;
		double Milliseconds = 0.0;
		std::atomic<bool> bDone{ false };
	};
	TSharedPtr<FShaping> Shaping;
	void TakeShapes(bool bAtOnce);
	TArray<uint8> ShownBroken;
	TArray<uint8> ShownFallen;
	TArray<FMovingRock> Moving;
	mutable TArray<const FCaveLuckRow*> LuckCache;
	float NextRumble = 0.f;
	float NextDust = 0.f;
	bool bWasLiftMoving = false;
	float NextSeep = 0.f;
	float SeepStart = -100.f;
	bool bLampsShaken = false;

	// server only
	FTimerHandle StepTimer;
	int32 StepCount = 0;
	int32 RunSeed = 0;
	int32 SkippedDays = 0;
	/** G-80: LoadCart() came before the cart */
	int32 SavedStone = 0;
	TArray<uint8> SavedFinds;
	TArray<uint8> SavedWear;
	/** G-157: the stones somebody has begun */
	struct FStoneWork
	{
		int32 All = 0;
		int32 FromVein = 0;
		/** G-228: blows on its crystals */
		int32 OnCrystal = 0;
		/** Veins struck so far */
		int32 Stage = 0;
		double LastAt = -1000.0;
		TWeakObjectPtr<ACH_Prisoner> LastBy;
	};
	TMap<int32, FStoneWork> StoneWorks;
	/** A hidden place has opened: any stone may have come to light */
	bool bVeinsEverywhere = false;
	/** Who has read the two hints */
	TSet<TWeakObjectPtr<AController>> ToldVein;
	TSet<TWeakObjectPtr<AController>> ToldPair;
	TSet<TWeakObjectPtr<AController>> ToldGem;
	/** Something has been dug, broken or searched today: the mine keeps its size when somebody joins */
	bool bTouched = false;
	/** Soil that is still there, on the grid of the digs */
	TBitArray<> SoilLeft;
	int32 SoilTotal = 0;
	/** G-227: cells taken out beyond the entrance; only they give stone for the quota */
	int32 SoilGone = 0;
	int32 StoneGiven = 0;
	bool bLastPrizeOut = false;
	TArray<bool> FindTaken;
	/** Absurd finds in today's order */
	TArray<FName> OddBag;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
	/** Who is in which kind of gas */
	TMap<TWeakObjectPtr<ACH_Prisoner>, ECaveRoom> InGas;
	/** Whose voice this cave has set to "inside a cave" */
	TSet<TWeakObjectPtr<ACH_Prisoner>> Marked;
	float NextTremorAt = 0.f;
	float StonesFallAt = 0.f;
	/** Stones on their way down and when they arrive */
	TArray<TPair<int32, float>> Landing;
	double NextSkipAt = 0.0;
	double ConfirmUntil = 0.0;
	TWeakObjectPtr<AController> ConfirmBy;
	/** G-106: guard patrolling inside this mine so pocketing contraband underground carries risk */
	UPROPERTY(Transient)
	TWeakObjectPtr<class AAI_GuardPatrol> MineGuard;
	void EnsureMineGuard();
};
