#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RYLookTypes.generated.h"

class UAnimSequence;
class UMaterialInterface;
class USkeletalMesh;
class UStaticMesh;

/** G-50: one row of DT_CharacterLooks: a body for a prisoner (rows Prisoner_1..n) or a guard (Guard_1..n). Looks only. */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYCharacterLookRow : public FTableRowBase
{
	GENERATED_BODY()

	/** On the shared V3 skeleton, so every clip and both anim graphs fit */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	TObjectPtr<USkeletalMesh> Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	TObjectPtr<UMaterialInterface> Material;

	/** The same skin and sleeve for the first-person arms (their UVs are the V3 body's) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	TObjectPtr<UMaterialInterface> ArmMaterial;

	/** G-63: his own arms for the first-person view (they bring their material); none: Koca's stay */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	TObjectPtr<USkeletalMesh> FirstPersonArms;

	/** The white number card on the chest, in the mesh's rest pose: its middle, the way it faces and its up */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	FVector CardAt = FVector(16.0, 8.53, 93.46);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	FVector CardNormal = FVector(0.317, 0.872, 0.372);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	FVector CardUp = FVector(-0.03, -0.432, 0.901);

	/** How far this head needs the headlamp moved from its place on the V3 head, in the mesh's rest pose, cm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	FVector HeadlampShift = FVector::ZeroVector;

	/** The strap goes around a cap or a bald head: how much larger the headlamp is worn */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Look")
	float HeadlampScale = 1.f;

	/** How many looks there are: rows <Prefix>_1, _2, ... up to the first one missing or without a body */
	static int32 Count(const UDataTable* Table, const TCHAR* Prefix)
	{
		int32 Num = 0;
		while (Find(Table, Prefix, Num))
		{
			++Num;
		}
		return Num;
	}

	/** The look with this index (from 0); null: no such row, or its body is missing (then nothing of it is used) */
	static const FRYCharacterLookRow* Find(const UDataTable* Table, const TCHAR* Prefix, int32 Index)
	{
		const FName Row(*FString::Printf(TEXT("%s_%d"), Prefix, Index + 1));
		const FRYCharacterLookRow* Look = Table && Index >= 0 && Table->GetRowMap().Contains(Row)
			? Table->FindRow<FRYCharacterLookRow>(Row, TEXT("Look"), false) : nullptr;
		return Look && Look->Mesh ? Look : nullptr;
	}
};

/** G-50: one more model of a ship: cabin, furniture, small things. Its origin is the hull's. */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYShipPart
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TObjectPtr<UStaticMesh> Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	bool bCollision = true;

	/** Not drawn farther than this, cm (0 = always) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float CullDistance = 0.f;
};

/** G-50: a lamp of a ship, in the hull's space */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYShipLight
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector At = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FLinearColor Color = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float Lumens = 1000.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float Radius = 600.f;

	/** G-168: strength of the lamp's mirror image on floors, tables and cards */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float SpecularScale = 1.f;

	/** G-169: casts shadows while somebody is near; one lamp per ship is enough */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	bool bCastShadows = false;

	/** G-169: half angle in degrees of a lamp that shines one way only (along Aim). 0: to all sides */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float Cone = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FRotator Aim = FRotator(-90.0, 0.0, 0.0);
};

/** G-100: a place on a ship where one prisoner can sit, in the hull's space */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYShipSeat
{
	GENERATED_BODY()

	/** The floor straight below the sitting pelvis */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector At = FVector::ZeroVector;

	/** The way he looks */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float Yaw = 0.f;

	/** A bar stool (seat 72 cm over the floor), else a sofa (42 cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	bool bBarStool = false;
};

/** G-50: one row of DT_ShipFits: what is inside a ship and who trades there. The numbers come from the models
 *  (SourceArt/Art/Ships/G50/<Ship>.json through Tools/UE5/import_ships_g50.py). */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYShipFitRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FRYShipPart> Parts;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FRYShipLight> Lights;

	/** The trader's feet in the hull's space, and the way he looks */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector TraderFeet = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float TraderYaw = 0.f;

	/** The [E] box, in the trader's space (cm; +X is where he looks) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector BoxCenter = FVector(60.0, 0.0, 92.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector BoxExtent = FVector(80.0, 95.0, 92.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TObjectPtr<USkeletalMesh> TraderMesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TObjectPtr<UAnimSequence> TraderIdle;

	/** G-161: the trader as a row of DT_AvatarPresets: the shared body in his own clothes. None: TraderMesh */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FName TraderLook;

	/** The casino's croupiers at their tables: X, Y, Z of the feet in the hull's space, W the way they look */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector4> Dealers;

	/** Old things the map has on this ship that the new models replace: mesh names, or "Light" for its lamps */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FName> HiddenRiders;

	/** A ship that lies free in the water: the ground on the map where people left aboard are put when it sails */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector ShoreSpot = FVector::ZeroVector;

	/** How far from its place on the map it moors, cm along the hull's own axes */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector MooringShift = FVector::ZeroVector;

	/** G-100: where prisoners can sit on this ship (AClubStage) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FRYShipSeat> Seats;

	/** G-100: the stage: from the middle of the podium over the floor to the hidden place behind the curtain. Empty: no stage */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector> StagePath;

	/** G-100: the way who dances there looks, and the podium's radius (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float StageYaw = 180.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float StageRadius = 135.f;

	/** G-100: the drinks on the counter: rows of DT_ClubDrinks, and where each stands (W: its yaw) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FName> DrinkKinds;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector4> DrinkPlaces;

	/** G-100: the stage's own two or three spot lights; they look at the podium */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector> StageLights;

	/** G-330: binoculars and telescopes one can look through (AShipSeats): the eye point, W: the way they look */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector4> Scopes;

	/** G-333: the piano (ARYInstrument). Its stool: the floor below the sitting pelvis, W: the way he looks. All zero: no piano */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	FVector4 PianoSeat = FVector4(0.0, 0.0, 0.0, 0.0);

	/** G-333: the keys in rising pitch: the hinge of each, W: 1 a black one. They all lie along PianoKeysYaw (towards the player) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TArray<FVector4> PianoKeys;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	float PianoKeysYaw = 0.f;

	/** G-333: the MIDI number of the first key (60: middle C) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	int32 PianoFirstNote = 48;

	/** Its ladder down to the water (the ships at the pier have their gangplanks from their own classes) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ship")
	TObjectPtr<UStaticMesh> Ladder;
};
