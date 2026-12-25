// Rocket Yard - G-165: the junk from a fishing hook, as far as it gets onto somebody. Giant underpants over the face, a diver's helmet, a swimming
// ring round the waist, rubber boots, false teeth in the trouser leg, the smell of a rotten sock, the soot of a mine. What lies about, is carried or
// thrown is an ACaveOddity; as soon as somebody wears it, it is a bit in here and no thing any more, until it comes off again.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_SeaJunk.generated.h"

class ACharacter;
class ACH_Prisoner;
class UMaterialInstanceDynamic;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class URYCharacterAnimInstance;
class UWBP_JunkView;
enum class ECaveOddity : uint8;
enum class ESeaCatchType : uint8;

/** Something everybody hears and sees once */
UENUM()
enum class ERYJunkFx : uint8 { StickOn, Clonk, RipOff, PopOff, Bounce, Bite, Shake };

UCLASS(ClassGroup = (RocketYard))
class ROCKETYARD_API UCOMP_SeaJunk : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_SeaJunk();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	static UCOMP_SeaJunk* Of(const ACH_Prisoner* Who);

	// ---- server
	/** What came out of the sea. From: where it leaves the water; Ashore: the dry spot before the angler; Sea, WaterZ: the water before him */
	static void Land(ESeaCatchType Type, ACH_Prisoner& Angler, const FVector& From, const FVector& Ashore, const FVector& Sea, float WaterZ);
	/** There is a place on him for it, and he is somebody one can put it on */
	bool CanTake(ECaveOddity Kind) const;
	/** Underpants, helmet, ring, a boot; By = who did it to him, null: nobody. False = there is no place for it */
	bool PutOn(ECaveOddity Kind, const ACH_Prisoner* By = nullptr);
	/** The false teeth hang on his trouser leg; QuietAt = the end of their life (world time) */
	bool Bite(double QuietAt);
	/** The sock rubs off */
	void StinkUp(float Seconds);
	/** He coughs, unless he has just done so */
	void CoughNow();
	void Blacken();
	/** Thrown off his feet, and he lies there for a while. False = nobody can do that to him now */
	bool Fling(const FVector& Velocity, float Seconds, const TCHAR* Words);
	/** He jumps: the teeth hold on a little less */
	void NoteJump();
	/** [E] of somebody whose friend wears junk; false = there is none in his reach */
	static bool HandlePull(ACH_Prisoner* By);

	// ---- every machine
	/** Part of his walking speed the boots and the teeth leave him */
	static float PaceOf(const ACH_Prisoner* Prisoner);
	static bool Stinks(const ACH_Prisoner* Who);
	/** Somebody somewhere wears something that can be pulled off */
	static bool AnyWorn();
	static bool CanPull(const ACH_Prisoner* By);
	static FText PullPrompt(const ACH_Prisoner* By);
	/** The camera has changed sides: what he wears on the head is not in the own view */
	void RefreshView();
	/** The giant underpants over the face of anybody with the shared body (a guard); null without the model */
	static UStaticMeshComponent* DrawUndiesOn(ACharacter* Who);

	// ---- owning client, the drop key
	/** What it would take off now, for the prompt card; empty: nothing, or it is known */
	FString GetTakeOffHint() const;
	/** True = the key was for something he wears */
	bool HandleTakeOffKey();

protected:
	/** One bit for everything that is on him; who joins late sees it too */
	enum EOn : uint16
	{
		OnUndies = 1 << 0,
		OnHelmet = 1 << 1,
		OnRing = 1 << 2,
		OnBootLeft = 1 << 3,
		OnBootRight = 1 << 4,
		OnBitten = 1 << 5,
		OnStink = 1 << 6,
		/** Black in the face, for the others; black before his own eyes */
		OnSoot = 1 << 7,
		OnSootEyes = 1 << 8,
		/** He has worn it long enough: from now on he gets it off by himself */
		OnHeadLoose = 1 << 9,
		OnRingLoose = 1 << 10,

		OnHead = OnUndies | OnHelmet,
		OnBoots = OnBootLeft | OnBootRight,
		/** A friend can pull it off; everybody takes his boots off himself */
		OnPullable = OnHead | OnRing | OnBitten
	};

	UPROPERTY(ReplicatedUsing = OnRep_Flags)
	uint16 Flags = 0;

	UFUNCTION()
	void OnRep_Flags();

	/** "Off with it": the server finds out what, and whether he may */
	UFUNCTION(Server, Reliable)
	void Server_TakeOff();

	/** Looks and sounds only; what matters is in Flags */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Fx(ERYJunkFx Fx);

private:
	/** One worn model */
	struct FPiece
	{
		uint16 On;
		const TCHAR* Model;
		const TCHAR* Bone;
		FVector At;
		/** -1 on the right foot: the boot is a left one */
		double Mirror;
		/** Not in his own view; a ring he sees when he looks down at himself */
		bool bHidden;
	};
	static const FPiece Pieces[];
	static const int32 NumPieces;

	ACH_Prisoner* Prisoner() const;
	double Now() const;
	bool Has(uint16 On) const { return (Flags & On) != 0; }

	// ---- server
	void ChangeFlags(uint16 NewFlags);
	void ServerTick();
	/** To = into his hands; null: it falls before him */
	void TakeOff(uint16 What, ACH_Prisoner* To);
	void ShakeTeeth();
	void Bump();
	double HeadSince = 0.0, RingSince = 0.0;
	double StinkUntil = 0.0, SootUntil = 0.0, SootEyesUntil = 0.0;
	double TeethQuietAt = 0.0;
	double NextPull = 0.0, NextTakeOff = 0.0, NextCough = 0.0, NextSmell = 0.0, NextVoice = 0.0, NextBump = 0.0;
	int32 Jumps = 0;
	/** The teeth: so many quick turns of the view to and fro, where it was last, how far this one went */
	int32 Swings = 0;
	float LastYaw = 0.f;
	float Swing = 0.f;
	float LastSwing = 0.f;
	double LastSwingAt = 0.0;

	// ---- every machine
	/** One bit of what he can take off himself right now; 0: nothing */
	uint16 OwnTakeOff() const;
	/** Whose junk he looks at from near, with free hands, and what of it */
	static UCOMP_SeaJunk* InReach(const ACH_Prisoner* By, uint16& OutWhat);
	FVector PlaceOf(uint16 What) const;
	/** Everything seen and heard of it follows Flags */
	void Apply();
	void ShowPieces();
	void ShowFlies();
	void ShowSoot(bool bBlack);
	/** The helmet covers hair and hat */
	void ShowHair(bool bShow);
	void ShowTick();
	void BindSteps();
	void OnStep(bool bLeft);
	static UStaticMeshComponent* Draw(ACharacter* Who, const FPiece& Piece, float Scale);

	uint16 Shown = 0;
	double BootsSince = -100.0;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Worn;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Flies;
	UPROPERTY(Transient) TObjectPtr<UWBP_JunkView> View;
	/** The body the pieces were put onto */
	TWeakObjectPtr<const USkeletalMesh> WornOn;
	struct FBlackened
	{
		TWeakObjectPtr<UMaterialInstanceDynamic> Look;
		FLinearColor Was = FLinearColor::White;
	};
	TArray<FBlackened> Blackened;
	TWeakObjectPtr<URYCharacterAnimInstance> StepAnim;
	FDelegateHandle StepHandle;
	double NextLook = 0.0, NextPuff = 0.0, NextChatter = 0.0;
	bool bHairHidden = false;
};
