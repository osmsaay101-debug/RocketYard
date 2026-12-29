// G-102: what lies on the bed of the tuktuk, and where. The pieces themselves are ACaveOddity (G-89), attached to the bed
#include "WorkStations/Tuktuk.h"

#include "Algo/Reverse.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/TuktukShape.h"
#include "WorkStations/TuktukStow.h"

using namespace TuktukShape;

int32 ATuktuk::CountLoad() const
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	return On.Num();
}

float ATuktuk::LoadShare() const
{
	const ACaveHopper* Hopper = ACaveHopper::OnBedOf(this); // G-265
	return FMath::Clamp(Hopper ? 0.25f + 0.75f * Hopper->FillPart() : static_cast<float>(CountLoad()) / FMath::Max(1, Settings().Capacity), 0.f, 1.f);
}

bool ATuktuk::IsBedAt(const FVector& Point) const
{
	return Now_.Stand == ETuktukStand::Wheels && IsBehindCab(Point);
}

bool ATuktuk::HasRoom() const
{
	return !ACaveHopper::OnBedOf(this) && CountLoad() < Settings().Capacity; // G-265: the box of the mine cart fills the bed
}

namespace
{
	struct FLying
	{
		ACaveOddity* Piece = nullptr;
		TuktukStow::FThing Thing;
		TuktukStow::FPut Put;
	};

	/** What lies level on the bed, the lowest first */
	void LyingOn(const ATuktuk* Tuktuk, const ACaveOddity* Except, TArray<FLying>& Out)
	{
		TArray<ACaveOddity*> On;
		ACaveOddity::GoodsOn(Tuktuk, On);
		for (ACaveOddity* Piece : On)
		{
			FLying One;
			One.Piece = Piece;
			if (Piece != Except && Piece->GetRootComponent()->GetAttachParent() == Tuktuk->GetBed())
			{
				One.Thing = TuktukStow::ThingOf(Piece);
				if (TuktukStow::FromBed(One.Thing, Piece->GetRootComponent()->GetRelativeTransform(), One.Put))
				{
					Out.Add(One);
				}
			}
		}
		Out.StableSort([](const FLying& A, const FLying& B) { return A.Put.Z < B.Put.Z; });
	}
}

bool ATuktuk::FindRoom(const ACaveOddity* Piece, const FVector* Aim, FTransform& OutOnBed) const
{
	if (ACaveHopper::OnBedOf(this))
	{
		return false;
	}
	TArray<FLying> Lying;
	LyingOn(this, Piece, Lying);
	TuktukStow::FLoad Load;
	for (const FLying& One : Lying)
	{
		Load.Add(One.Thing, One.Put);
	}
	const TuktukStow::FThing Thing = TuktukStow::ThingOf(Piece);
	const FVector2D On = Aim ? FVector2D(Bed->GetComponentTransform().InverseTransformPosition(*Aim)) : FVector2D::ZeroVector;
	TuktukStow::FPut Put;
	if (!Load.FindPlace(Thing, Aim ? &On : nullptr, Put))
	{
		return false;
	}
	OutOnBed = TuktukStow::ToBed(Thing, Put);
	return true;
}

bool ATuktuk::Stow(ACaveOddity* Piece, const FVector* Aim)
{
	FTransform At;
	if (!HasAuthority() || !Piece || Now_.Stand != ETuktukStand::Wheels || !FindRoom(Piece, Aim, At))
	{
		return false;
	}
	Piece->StowAt(Bed, At);
	return true;
}

bool ATuktuk::IsInside(const FVector& Point) const
{
	const FVector On = Bed->GetComponentTransform().InverseTransformPosition(Point);
	return On.X > BedBack + 3.0 && On.X < BedFront - 3.0 && FMath::Abs(On.Y) < BedSide - 3.0;
}

void ATuktuk::PutBeside(ACaveOddity* Piece) const
{
	const double Side = Bed->GetComponentTransform().InverseTransformPosition(Piece->GetActorLocation()).Y < 0.0 ? -1.0 : 1.0;
	const FVector Half = Piece->GetHalfSize();
	Piece->SetActorLocation(GetActorTransform().TransformPosition(FVector((BedFront + BedBack) * 0.5, Side * (HalfWide + 15.0 + Half.Size2D()), BoardTop)), false, nullptr, ETeleportType::TeleportPhysics);
	Piece->Spill(FVector::ZeroVector);
}

bool ATuktuk::FindGroundBeside(const UWorld* World, const FVector& Over, const AActor* Ignored, FVector& OutGround)
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukBeside), false, Ignored);
	FHitResult Under;
	if (!World || !World->LineTraceSingleByChannel(Under, Over + FVector(0.0, 0.0, 20.0), Over - FVector(0.0, 0.0, 60.0), ECC_Pawn, Params) || !Under.GetActor())
	{
		return false;
	}
	const ATuktuk* Tuktuk = Cast<ATuktuk>(Under.GetActor());
	Tuktuk = Tuktuk ? Tuktuk : Cast<ATuktuk>(Under.GetActor()->GetAttachParentActor()); // or a piece of its load
	if (!Tuktuk)
	{
		return false;
	}
	Params.AddIgnoredActor(Tuktuk);
	const FTransform At = Tuktuk->GetActorTransform();
	const FVector On = At.InverseTransformPosition(Over);
	const double Near = On.Y < 0.0 ? -1.0 : 1.0;
	for (const double Side : { Near, -Near })
	{
		const FVector Out = At.TransformPosition(FVector(FMath::Clamp(On.X, BedBack, BedFront), Side * (HalfWide + 45.0), BoardTop));
		FHitResult Down;
		if (!World->LineTraceTestByChannel(At.TransformPosition(FVector(On.X, 0.0, BoardTop + 20.0)), Out, ECC_WorldStatic, Params)
			&& World->LineTraceSingleByChannel(Down, Out, Out - FVector(0.0, 0.0, 300.0), ECC_WorldStatic, Params) && Down.ImpactNormal.Z > 0.7)
		{
			OutGround = Down.ImpactPoint;
			return true;
		}
	}
	return false;
}

void ATuktuk::RestackSoon()
{
	// Several can leave at once (the quota box): they are looked at together
	if (HasAuthority() && !bRestack && !IsActorBeingDestroyed())
	{
		bRestack = true;
		GetWorldTimerManager().SetTimerForNextTick(this, &ATuktuk::Restack);
	}
}

void ATuktuk::Restack()
{
	bRestack = false;
	if (!HasAuthority() || Now_.Stand != ETuktukStand::Wheels)
	{
		return;
	}
	TArray<FLying> Lying;
	LyingOn(this, nullptr, Lying);
	auto TooHigh = [](const FLying& One, const TuktukStow::FPut& Put)
	{
		return Put.Z + One.Thing.Way[Put.bTurned]->Tall > TuktukStow::Most;
	};
	TArray<TuktukStow::FPut> Was;
	TArray<int32> Moved;
	TuktukStow::FLoad Load;
	for (int32 i = 0; i < Lying.Num(); ++i)
	{
		// What still lies well stays, or comes straight down
		FLying& One = Lying[i];
		Was.Add(One.Put);
		if (Load.Drop(One.Thing, One.Put) != TuktukStow::EHold::None && !TooHigh(One, One.Put))
		{
			Load.Add(One.Thing, One.Put);
		}
		else
		{
			One.Put = Was[i];
			Moved.Add(i);
		}
	}
	bool bAll = true;
	for (const int32 i : Moved)
	{
		// What held it is gone: the nearest place where it lies well. After all the others, so that nothing slips in below them
		FLying& One = Lying[i];
		const FVector2D Aim(TuktukStow::ToBed(One.Thing, One.Put).GetLocation());
		TuktukStow::FPut Other;
		if (Load.FindPlace(One.Thing, &Aim, Other))
		{
			One.Put = Other;
		}
		else
		{
			bAll = false;
			Load.Drop(One.Thing, One.Put);
		}
		Load.Add(One.Thing, One.Put);
	}
	if (!bAll)
	{
		// One found no place: all of them once more, the big ones first
		TArray<int32> Order;
		for (int32 i = 0; i < Lying.Num(); ++i)
		{
			Order.Add(i);
		}
		Order.StableSort([&](int32 A, int32 B) { return Lying[A].Thing.Way[0]->Low.Num() > Lying[B].Thing.Way[0]->Low.Num(); });
		TuktukStow::FLoad Anew;
		TArray<TuktukStow::FPut> Puts;
		Puts.SetNum(Lying.Num());
		bAll = true;
		for (const int32 i : Order)
		{
			bAll = bAll && Anew.FindPlace(Lying[i].Thing, nullptr, Puts[i]);
			if (bAll)
			{
				Anew.Add(Lying[i].Thing, Puts[i]);
			}
		}
		for (int32 i = 0; bAll && i < Lying.Num(); ++i)
		{
			Lying[i].Put = Puts[i];
		}
	}
	for (int32 i = 0; i < Lying.Num(); ++i)
	{
		const TuktukStow::FPut& Put = Lying[i].Put;
		if (Was[i].X != Put.X || Was[i].Y != Put.Y || Was[i].bTurned != Put.bTurned || FMath::Abs(Was[i].Z - Put.Z) > 0.3f)
		{
			Lying[i].Piece->StowAt(Bed, TuktukStow::ToBed(Lying[i].Thing, Put));
		}
	}
}

void ATuktuk::StowSaved(const TArray<TPair<ACaveOddity*, FTransform>>& Pieces)
{
	if (!HasAuthority())
	{
		return;
	}
	TArray<FLying> In, Rest;
	for (const TPair<ACaveOddity*, FTransform>& Saved : Pieces)
	{
		FLying One;
		One.Piece = Saved.Key;
		One.Thing = TuktukStow::ThingOf(Saved.Key);
		const bool bKnown = TuktukStow::FromBed(One.Thing, Saved.Value, One.Put);
		One.Put.Z = static_cast<float>(Saved.Value.GetLocation().Z - BedFloor - One.Thing.HalfHeight);
		(bKnown ? In : Rest).Add(One);
	}
	auto Lower = [](const FLying& A, const FLying& B) { return A.Put.Z < B.Put.Z; };
	In.StableSort(Lower);
	TArray<FLying> Before;
	LyingOn(this, nullptr, Before);
	TuktukStow::FLoad Load;
	for (const FLying& One : Before)
	{
		Load.Add(One.Thing, One.Put);
	}
	for (FLying& One : In)
	{
		// As it was left, when that is still a place
		const float Was = One.Put.Z;
		if (Load.Drop(One.Thing, One.Put) != TuktukStow::EHold::None && FMath::Abs(One.Put.Z - Was) < 2.f && One.Put.Z + One.Thing.Way[One.Put.bTurned]->Tall <= TuktukStow::Most)
		{
			Load.Add(One.Thing, One.Put);
			One.Piece->StowAt(Bed, TuktukStow::ToBed(One.Thing, One.Put));
		}
		else
		{
			One.Put.Z = Was;
			Rest.Add(One);
		}
	}
	Rest.StableSort(Lower);
	for (FLying& One : Rest) // a save of the smaller bed
	{
		if (Load.FindPlace(One.Thing, nullptr, One.Put))
		{
			Load.Add(One.Thing, One.Put);
			One.Piece->StowAt(Bed, TuktukStow::ToBed(One.Thing, One.Put));
		}
		else
		{
			PutBeside(One.Piece);
		}
	}
}

void ATuktuk::BringTo(const AActor* Box, TArray<ACaveOddity*>& Out)
{
	if (HasAuthority() && Box && FMath::Abs(Now_.Speed) <= 60.f && FVector::Dist2D(Box->GetActorLocation(), GetActorLocation()) <= Settings().DeliverRange)
	{
		TArray<ACaveOddity*> On;
		ACaveOddity::GoodsOn(this, On);
		Algo::Reverse(On); // the last one put on lies on top
		Out.Append(On);
	}
}

void ATuktuk::SetLoad(const TArray<FInventoryItemData>& InLoad)
{
	if (!HasAuthority())
	{
		return;
	}
	int32 Room = Settings().Capacity - CountLoad();
	for (const FInventoryItemData& Item : InLoad)
	{
		// One by one as long as there is room; the rest of it comes in one crate, so that nothing is lost
		int32 Left = ACaveOddity::IsGoods(Item) ? FMath::Max(1, Item.Quantity) : 0;
		while (Left > 0)
		{
			FInventoryItemData Part = Item;
			Part.Quantity = Room > 6 ? 1 : Left;
			ACaveOddity* Piece = ACaveOddity::PopGoods(GetWorld(), Part, GetActorTransform().TransformPosition(FVector((BedFront + BedBack) * 0.5, 0.0, 240.0)), FVector::ZeroVector);
			if (!Piece)
			{
				break;
			}
			Left -= Part.Quantity;
			--Room;
			if (!Stow(Piece))
			{
				PutBeside(Piece);
			}
		}
	}
}

void ATuktuk::DebugLoad(FName ItemId, int32 Count)
{
	FInventoryItemData Item;
	Item.ItemId = ItemId;
	Item.DisplayName = FText::FromName(ItemId);
	Item.QuotaValue = 1;
	Item.Quantity = Count;
	SetLoad({ Item });
}
