#include "WorkStations/CaughtMole.h"
#include "WorkStations/FarmCropPlot.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Core/PC_PrisonerController.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Where the parts hang (cm), as in AFarmMole; the body reaches from its feet to the ears
	const FVector HeldNeck(4.f, 0.f, 36.f);
	const FVector HeldShoulder(-1.f, 18.5f, 31.f);
	const FVector HeldSnout(29.8f, 0.f, 14.4f);
	const FBox HeldBox(FVector(-24.0, -19.0, -20.0), FVector(63.0, 19.0, 18.0)); // in the directions of a fish: x = up, z = its back
	constexpr double HeldSize = 0.55;
}

ACaughtMole::ACaughtMole()
{
	Stand = CreateDefaultSubobject<USceneComponent>(TEXT("Stand"));
	Stand->SetupAttachment(CatchMesh);
	// Its up is the head of the fish, its back the back of the fish
	Stand->SetRelativeRotation(FRotationMatrix::MakeFromXZ(-FVector::UpVector, FVector::ForwardVector).Rotator());

	auto MakePart = [this](const TCHAR* Name, USceneComponent* Parent, const FVector& At, const TCHAR* Path, const FVector& Scale = FVector::OneVector)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(Parent);
		Part->SetRelativeLocation(At);
		Part->SetRelativeScale3D(Scale);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCastShadow(false);
		ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(Path);
		Part->SetStaticMesh(Mesh.Object);
		return Part;
	};
	MakePart(TEXT("MoleBody"), Stand, FVector::ZeroVector, TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Body.SM_FarmMole_Body"));
	Head = MakePart(TEXT("MoleHead"), Stand, HeldNeck, TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Head.SM_FarmMole_Head"));
	MakePart(TEXT("MoleNose"), Head, HeldSnout, TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Nose.SM_FarmMole_Nose"));
	ArmLeft = MakePart(TEXT("MoleArmLeft"), Stand, HeldShoulder * FVector(1.f, -1.f, 1.f), TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Arm.SM_FarmMole_Arm"));
	ArmRight = MakePart(TEXT("MoleArmRight"), Stand, HeldShoulder, TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Arm.SM_FarmMole_Arm"), FVector(1.f, -1.f, 1.f));
}

bool ACaughtMole::PutInHands(ACH_Prisoner& Who, const FVector& From, const TArray<FInventoryItemData>& InBelly)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACaughtMole* Mole = Who.GetWorld()->SpawnActor<ACaughtMole>(StaticClass(), From, FRotator::ZeroRotator, Params);
	if (!Mole)
	{
		return false;
	}
	Mole->Belly = InBelly;
	Mole->PutInHandOf(Who);
	return true;
}

FString ACaughtMole::TextOf(const TArray<FInventoryItemData>& Things)
{
	TArray<FString> Names;
	TArray<int32> Counts;
	for (const FInventoryItemData& Thing : Things)
	{
		const FString Name = Thing.DisplayName.IsEmpty() ? Thing.ItemId.ToString() : Thing.DisplayName.ToString();
		int32 At = Names.Find(Name);
		if (At == INDEX_NONE)
		{
			At = Names.Add(Name);
			Counts.Add(0);
		}
		Counts[At] += FMath::Max(1, Thing.Quantity);
	}
	FString Out;
	for (int32 i = 0; i < Names.Num(); ++i)
	{
		Out += FString::Printf(TEXT("%s%d %s"), i ? TEXT(", ") : TEXT(""), Counts[i], *Names[i]);
	}
	return Out;
}

bool ACaughtMole::GetModelBox(FBox& Out) const
{
	Out = HeldBox;
	return true;
}

void ACaughtMole::RefreshMeshAndCollision()
{
	SetActorScale3D(FVector(HeldSize));
	GrabShape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorEnableCollision(false);
	if (HasAuthority() && IsReplicatingMovement())
	{
		SetReplicateMovement(false); // every machine hangs it up by itself
	}
}

void ACaughtMole::BendTail(float Part)
{
	// It swims in the air with its shovels and turns its head away from him
	ArmRight->SetRelativeRotation(FRotator(18.f + 40.f * Part, 30.f, 10.f));
	ArmLeft->SetRelativeRotation(FRotator(18.f - 40.f * Part, -30.f, -10.f));
	Head->SetRelativeRotation(FRotator(5.f * FMath::Abs(Part), 20.f * Part, 7.f * Part));
}

FString ACaughtMole::GetGrabbedLine() const
{
	return TEXT("KÖSTEBEĞİ SÖKTÜN! Ağzı dolu, [SOL TIK] ile iki kez tokatla.");
}

FText ACaughtMole::GetInteractPrompt_Implementation() const
{
	return FText::FromString(FString::Printf(TEXT("[SOL TIK] Köstebeği tokatla (%d/2)"), 2 - SlapsRemaining));
}

void ACaughtMole::GiveFishTo(ACH_Prisoner* To)
{
	if (bGiven || IsActorBeingDestroyed() || !To)
	{
		return;
	}
	bGiven = true;
	const TArray<FInventoryItemData> Things = MoveTemp(Belly);
	Leave(To, false); // the hands are free before the corn comes into them
	AFarmMole::SpitOut(*To, Things);
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(To->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Köstebek çaldıklarını çıkardı: %s"), *TextOf(Things))), ENotifySeverity::Success);
	}
}

bool ACaughtMole::DropFromHolder(ACH_Prisoner* Holder, bool bOnPurpose)
{
	if (!HasAuthority() || bGiven || !IsValid(Holder) || HoldingPrisoner != Holder)
	{
		return false;
	}
	if (SlapsRemaining <= 0 && bOnPurpose)
	{
		GiveFishTo(Holder);
		return true;
	}
	bGiven = true;
	Leave(Holder, true);
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Holder->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Köstebek elinden kaçtı, çaldıkları da gitti!")), ENotifySeverity::Warning);
	}
	return true;
}

void ACaughtMole::DropByItself()
{
	bGiven = true;
	Leave(IsValid(HoldingPrisoner) ? HoldingPrisoner.Get() : nullptr, true);
}

void ACaughtMole::Leave(ACH_Prisoner* From, bool bWithLoot)
{
	if (ADenseCornfieldManager* Field = bWithLoot ? ADenseCornfieldManager::Find(GetWorld()) : nullptr)
	{
		for (const FInventoryItemData& Thing : Belly)
		{
			Field->NoteStolen(Thing);
		}
	}
	SetActorHiddenInGame(true);
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	if (From)
	{
		FVector Ground;
		if (UCOMP_PrisonerCarry::FindGroundBefore(*From, 75.f, this, Ground))
		{
			AFarmMole::DigInAt(GetWorld(), Ground, From->GetActorRotation().Yaw + 180.f);
		}
		From->ClearHeldFloppingFish(this);
	}
	Destroy();
}
