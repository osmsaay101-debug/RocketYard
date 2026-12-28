#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "ClubStage.generated.h"

class ACH_Prisoner;
class APirateBoatBase;
class UAnimSequence;
class UAudioComponent;
class UBoxComponent;
class UCapsuleComponent;
class UInstancedStaticMeshComponent;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

struct FRYShipFitRow;

/** G-100: one row of DT_ClubDrinks */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYClubDrinkRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club", meta = (ClampMin = "0"))
	int32 Price = 5;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club", meta = (ClampMin = "1", ClampMax = "20"))
	int32 Sips = 4;

	/** Energy that one sip gives back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club", meta = (ClampMin = "0"))
	float EnergyPerSip = 10.f;

	/** How often a sip ends in a burp, 0..1 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club", meta = (ClampMin = "0", ClampMax = "1"))
	float BurpChance = 0.f;

	/** Opened with a hiss, else poured */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	bool bFizzy = false;

	/** Real size, origin at the middle of its bottom */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	TObjectPtr<UStaticMesh> Mesh;

	/** What is in it, origin at the liquid's bottom: gets lower with every sip. Null: it is not seen */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	TObjectPtr<UStaticMesh> Liquid;

	/** The liquid's bottom above the glass's (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	float LiquidBottom = 1.f;

	/** Where the fist closes round it, above the bottom (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Club")
	float GripHeight = 7.f;
};

UENUM(BlueprintType)
enum class EClubPerformer : uint8
{
	Dancer,
	/** The ugly uncle who takes over when nobody throws money */
	Dayi
};

/** What the server says about the stage. Where somebody stands and which step he makes follows from it and the server's clock. */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FClubAct
{
	GENERATED_BODY()

	/** Who dances (or comes to) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	EClubPerformer Who = EClubPerformer::Dancer;

	/** It began with a change: the other one leaves first */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	bool bChange = false;

	/** Nobody pays: she looks at her watch */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	bool bBored = false;

	/** Server clock */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	double Since = 0.0;
};

/** A drink in somebody's hand */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FClubDrink
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	TObjectPtr<ACH_Prisoner> Who;

	/** Index into the ship's DrinkKinds */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	uint8 Kind = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Club")
	uint8 SipsLeft = 0;
};

/** A short thing everybody sees and hears */
UENUM()
enum class EClubFx : uint8
{
	Toss,
	Buy,
	Sip,
	Burp,
	PutDown
};

/** Where the act is at a moment (every machine computes the same) */
struct FClubMoment
{
	enum class EStep : uint8 { Leaving, WalkingOff, Empty, WalkingOn, Dancing };
	EStep Step = EStep::Dancing;
	/** Who is seen */
	EClubPerformer Who = EClubPerformer::Dancer;
	/** Seconds since this step began */
	float Time = 0.f;
	/** Along the way from the podium to the curtain (cm) */
	float Way = 0.f;
};

/**
 * G-100: the show on the club ship ("Dansöz Teknesi"): the stage, the seats and the bar.
 *
 *   Stage. The dancer dances for the people aboard. Money thrown at her comes out of the thrower's own pocket and lies on the podium.
 *   When nobody has thrown any for PatienceSeconds (counted only while somebody is aboard) she walks off behind the curtain and
 *   the ugly uncle (Dayi) comes out and dances instead. Money thrown at him is collected to bring her back: at ReturnCost he bows out.
 *   The server keeps only who, since when and how much; every machine computes place and step from the server's clock, so that late
 *   joiners see the same and the steps fall on the music everywhere.
 *   Seats. Every sofa place and bar stool of DT_ShipFits holds one prisoner (ACH_Prisoner::SitInSeat).
 *   Bar. No alcohol: soda, salgam, ayran and lemonade (DT_ClubDrinks). The glass stays in the hand, a click is a sip.
 *
 * It rides on the ship (UCOMP_BoatVoyage::AddPassenger) with the hull's own origin, so all places of the ship's row hold as they are.
 */
UCLASS()
class ROCKETYARD_API AClubStage : public AActor, public IInteractableInterface
{
	GENERATED_BODY()
	friend class FRYClubStageTest;
	friend class AClubGlass;

public:
	AClubStage();

	/** Server: the show of this boat (once) */
	static AClubStage* SpawnFor(APirateBoatBase* Boat);

	/** The stage of this world, null when there is none */
	static AClubStage* Get(const UObject* WorldContext);

	/** The stage he sits at, null when he does not */
	static AClubStage* SatOn(const ACH_Prisoner* Prisoner);

	/** The drink in his hand, null when there is none */
	static const FClubDrink* DrinkOf(const ACH_Prisoner* Prisoner);

	/** Owning client, [E]: throws money, takes a drink or puts his own down. False: nothing of the club's */
	static bool HandleUseKey(ACH_Prisoner* Prisoner);

	/** Owning client, left click: a sip */
	static bool HandleClick(ACH_Prisoner* Prisoner);

	/** Owning client: what the keys do for him here; OutProgress: above 0 fills the bar under it */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner, float& OutProgress);
	/** G-220: where the key of the seat, the drink or the dancer he looks at stands (RYKeyPlaces.cpp) */
	static bool LookPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override;

	// ---- server; each of them checks who, how far and how often by itself
	void ServerToss(ACH_Prisoner* Prisoner);
	void ServerBuy(ACH_Prisoner* Prisoner, int32 Kind);
	void ServerSip(ACH_Prisoner* Prisoner);
	void ServerPutDown(ACH_Prisoner* Prisoner);
	/** G-103: the drop key: his glass stands on the ground before him; false = he has none, or there is no room */
	bool ServerDrop(ACH_Prisoner* Prisoner);
	/** G-103: takes a glass somebody let go of, as full as it is */
	void ServerTake(ACH_Prisoner* Prisoner, class AClubGlass* Glass);
	void SitDown(ACH_Prisoner* Prisoner, int32 Seat);
	/** Up and onto a free spot beside the seat */
	void StandUp(ACH_Prisoner* Prisoner);

	/**
	 * Every frame, looks only: something small of real size in his right fist, in his own view or on his body. bInView: where it hangs
	 * now. T: how far the sip or puff is (0..1, more = over). bLit: at the mouth its top points away from the face (a cigarette)
	 */
	static void HoldInHand(ACH_Prisoner* Who, UStaticMeshComponent* Thing, bool& bInView, float GripHeight, float T);

	/** Where the eyes of who sits there are, from the seat point (X the way he faces, Z up from the floor) */
	static FVector GetSeatEye(const ACH_Prisoner* Prisoner);

	/** The ship is moored: the show is on */
	bool IsOpen() const;
	bool HasShip() const { return Fit != nullptr; }

	const FClubAct& GetAct() const { return Act; }
	int32 GetPaidForReturn() const { return PaidForReturn; }
	FClubMoment GetMoment() const;
	/** Where who is on the stage stands now (every machine) */
	FVector GetPerformerLocation() const;

	// ---- settings
	/** So long the dancer dances for nothing, with somebody aboard (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "5"))
	float PatienceSeconds = 75.f;

	/** After this much of it she begins to look at her watch (0..1) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "0", ClampMax = "1"))
	float BoredAfter = 0.6f;

	/** One throw (coins) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "1"))
	int32 TossCost = 10;

	/** So much thrown at the uncle, by everybody together, brings the dancer back (coins) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "1"))
	int32 ReturnCost = 60;

	/** Farthest a throw reaches (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	float TossRange = 900.f;

	/** Farthest a drink or a seat can be from the eyes (cm), measured by the server */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	float ReachRange = 260.f;

	/** The server takes at most one throw, purchase or sip of a prisoner in this time (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "0.05"))
	float UseCooldown = 0.45f;

	/** One sip takes this long (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "0.2"))
	float SipSeconds = 1.6f;

	/** Notes of one throw, and as many as lie on the podium at most */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "1", ClampMax = "10"))
	int32 BillsPerToss = 3;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "10", ClampMax = "200"))
	int32 MostBills = 75;

	/** The angry or proud end of a dance, the empty stage in between (s); how fast each of them walks (cm/s, as the clips are made) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	FVector2D LeaveSeconds = FVector2D(1.6, 2.0);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	float EmptySeconds = 1.8f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	FVector2D WalkSpeed = FVector2D(110.0, 85.0);

	/** Length of the music loops (s) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	float MusicSeconds = 32.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club", meta = (ClampMin = "0", ClampMax = "2"))
	float MusicVolume = 0.55f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club")
	float StageLumens = 14.f;

	/** The night boat with the stage (DT_NightBoats) */
	static const FName BoatId;

	static constexpr int32 MaxSeats = 56;
	static constexpr int32 MaxDrinks = 4;
	static constexpr int32 MaxStageLights = 3;

protected:
	/** The night boat it belongs to */
	UPROPERTY(Replicated)
	TObjectPtr<APirateBoatBase> Boat;

	UPROPERTY(ReplicatedUsing = OnRep_Act)
	FClubAct Act;

	/** Notes thrown at who is there now; the podium shows the last MostBills of them */
	UPROPERTY(ReplicatedUsing = OnRep_Bills)
	int32 BillsThrown = 0;

	/** Coins thrown at the uncle so far */
	UPROPERTY(Replicated)
	int32 PaidForReturn = 0;

	UPROPERTY(Replicated)
	TArray<FClubDrink> Drinks;

	UFUNCTION()
	void OnRep_Act();
	UFUNCTION()
	void OnRep_Bills();

	/** Looks and sounds only. Unreliable: what matters is replicated above */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Fx(ACH_Prisoner* Who, EClubFx Fx, uint8 Kind, int32 FirstBill);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<USkeletalMeshComponent>> Bodies;

	/** Nobody walks through who dances */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UCapsuleComponent> StageBlock;

	/** Seats and [F] boxes in one, their middle on the floor. Made in the constructor: the same names on every machine, a seat is replicated by name */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UBoxComponent>> SeatBoxes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UBoxComponent>> DrinkBoxes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> DrinkMeshes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> DrinkLiquids;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UInstancedStaticMeshComponent> Bills;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<USpotLightComponent>> StageLights;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UAudioComponent> Music;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> DrinksTable;

	/** By EClubPerformer */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TArray<TObjectPtr<USkeletalMesh>> BodyMeshes;
	/** G-274: how the uncle is dressed, a row of DT_AvatarPresets */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	FName DayiLook = TEXT("Club_Dayi");
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TArray<TObjectPtr<UAnimSequence>> DanceClips;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TArray<TObjectPtr<UAnimSequence>> WalkClips;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TArray<TObjectPtr<UAnimSequence>> LeaveClips;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TArray<TObjectPtr<UAnimSequence>> ThanksClips;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TObjectPtr<UAnimSequence> BoredClip;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TObjectPtr<UAnimSequence> DrinkClip;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Looks")
	TObjectPtr<UAnimSequence> TossClip;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TArray<TObjectPtr<USoundBase>> MusicLoops;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TArray<TObjectPtr<USoundBase>> FlickSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TArray<TObjectPtr<USoundBase>> GulpSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TArray<TObjectPtr<USoundBase>> BurpSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> ScratchSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> DrumRollSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> CheerSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> BooSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> JingleSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> FizzSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> PourSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundBase> GlassDownSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Club|Sounds")
	TObjectPtr<USoundAttenuation> CloseSounds;

private:
	enum class ELook : uint8 { None, Drink, Seat, Performer, Other };
	struct FLook
	{
		ELook What = ELook::None;
		int32 Index = INDEX_NONE;
		FVector At = FVector::ZeroVector;
	};

	/** Every machine: the ship is known: takes the stage aboard and puts everything of its row in place. False: not yet */
	bool GoAboard();
	double ServerNow() const;

	/** What he looks at along his own view, on his own machine */
	FLook FindLook(const ACH_Prisoner* Prisoner) const;
	/** The box a use key's trace of the server hits */
	int32 SeatIndexOf(const UActorComponent* Component) const;
	int32 DrinkIndexOf(const UActorComponent* Component) const;
	ACH_Prisoner* SeatedIn(int32 Seat) const;
	const FRYClubDrinkRow* DrinkRow(int32 Kind) const;
	/** Hands free enough for a note or a glass, on his feet or on a seat of the ship */
	bool CanUseClub(const ACH_Prisoner* Prisoner) const;
	/** The server's clock for this prisoner; true once per UseCooldown */
	bool TakeTurn(ACH_Prisoner* Prisoner);
	/** Straight sight from his eyes to who dances */
	bool SeesStage(const ACH_Prisoner* Prisoner) const;
	bool AnyoneAboard() const;
	void TellAboard(const FString& Text) const;
	void StartAct(EClubPerformer Who, bool bChange);
	void ServerWatch(float Seconds);

	/** The act Age seconds after it began */
	FClubMoment MomentAt(double Age) const;
	/** The point this far from the podium on the way behind the curtain; the hull's space */
	FVector AlongWay(float Way, FVector* OutDirection = nullptr) const;

	void UpdatePerformers(float DeltaSeconds);
	void UpdateShow(const FClubMoment& Now, float DeltaSeconds);
	void UpdateBills(float DeltaSeconds);
	void UpdateDrinks(float DeltaSeconds);
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume = 1.f, float Pitch = 1.f) const;
	FTransform BillAtRest(int32 Bill) const;

	const FRYShipFitRow* Fit = nullptr;
	float WayLength = 0.f;
	FVector Podium = FVector::ZeroVector;

	// ---- server
	float Unpaid = 0.f;
	float WatchClock = 0.f;
	bool bWasOpen = false;
	bool bWarned = false;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> NextUse;

	// ---- looks (every machine but a dedicated server)
	struct FFlight
	{
		int32 Bill = 0;
		FVector From = FVector::ZeroVector; // the hull's space
		float Age = 0.f;
	};
	TArray<FFlight> Flights;
	int32 BillsShown = 0;
	/** A note in the thrower's own fist until it flies */
	TWeakObjectPtr<ACH_Prisoner> Thrower;
	float ThrowAge = 100.f;

	struct FGlass
	{
		TWeakObjectPtr<ACH_Prisoner> Who;
		TWeakObjectPtr<UStaticMeshComponent> Glass;
		TWeakObjectPtr<UStaticMeshComponent> Liquid;
		int32 Kind = INDEX_NONE;
		/** Seconds since the sip began */
		float SipAge = 100.f;
		float Level = 1.f;
		/** It hangs on the own view, not on the body */
		bool bInView = false;
	};
	TArray<FGlass> Glasses;
	FGlass* GlassOf(const ACH_Prisoner* Who);

	int32 MusicOf = INDEX_NONE;
	double MusicSince = 0.0;
	bool bLooked = false;
	FClubMoment::EStep LastStep = FClubMoment::EStep::Dancing;
	float ThanksAge = 100.f;
	float ShownYaw = 0.f;
	float LightMix = 0.f;
};
