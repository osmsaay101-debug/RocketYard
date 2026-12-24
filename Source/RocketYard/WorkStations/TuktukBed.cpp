// G-102: what lies on the bed of the tuktuk, and where. The pieces themselves are ACaveOddity (G-89), attached to the bed
#include "WorkStations/Tuktuk.h"

#include "Algo/Reverse.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/TuktukShape.h"

using namespace TuktukShape;

int32 ATuktuk::CountLoad() const
{
	TArray<ACaveOddity*> On;
	ACaveOddity::GoodsOn(this, On);
	return On.Num();
}

float ATuktuk::LoadShare() const
{
	return FMath::Clamp(static_cast<float>(CountLoad()) / FMath::Max(1, Settings().Capacity), 0.f, 1.f);
}

bool ATuktuk::IsBedAt(const FVector& Point) const
{
	return Now_.Stand == ETuktukStand::Wheels && IsBehindCab(Point);
}

bool ATuktuk::FindRoom(const FVector& Half, const AActor* Ignore, FTransform& Out) const
{
	// Inside the boards: from the front wall to the gate, up to an arm's length above the floor
	constexpr double Front = BedFront, Back = BedBack, Side = BedSide, High = 105.0, Gap = 1.0;
	const FTransform Here = Bed->GetComponentTransform();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TuktukRoom), false, Ignore);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It);
	}
	double Lowest = High;
	for (const bool bTurned : { false, true })
	{
		const double A = (bTurned ? Half.Y : Half.X) + Gap, B = (bTurned ? Half.X : Half.Y) + Gap;
		if (2.0 * A > Front - Back || B > Side)
		{
			continue;
		}
		const int32 Rows = FMath::FloorToInt((Front - Back) / (2.0 * A)), Files = FMath::Max(1, FMath::FloorToInt(Side / B));
		const FQuat Rot = Here.GetRotation() * FRotator(0.f, bTurned ? 90.f : 0.f, 0.f).Quaternion();
		for (int32 Row = 0; Row < Rows; ++Row)
		{
			for (int32 File = 0; File < Files; ++File)
			{
				const FVector Over(Front - A * (2 * Row + 1), (File - (Files - 1) * 0.5) * 2.0 * B, BedFloor + High + Half.Z);
				const FVector From = Here.TransformPosition(Over), To = Here.TransformPosition(FVector(Over.X, Over.Y, BedFloor + Half.Z - 2.0));
				FHitResult Down, Under;
				if (!GetWorld()->SweepSingleByChannel(Down, From, To, Rot, ECC_WorldStatic, FCollisionShape::MakeBox(Half - FVector(0.4)), Params) || Down.bStartPenetrating)
				{
					continue;
				}
				const double Height = Here.InverseTransformPosition(Down.Location).Z - Half.Z - BedFloor;
				// A little lower is no reason to leave the front
				if (Height < Lowest - 3.0 && GetWorld()->LineTraceSingleByChannel(Under, Down.Location, Down.Location - Here.GetUnitAxis(EAxis::Z) * (Half.Z + 7.0), ECC_WorldStatic, Params))
				{
					Lowest = Height;
					Out = FTransform(Rot, Down.Location);
				}
			}
		}
	}
	return Lowest < High;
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
			FTransform At;
			if (FindRoom(Piece->GetHalfSize(), Piece, At))
			{
				Piece->LayDown(At, Bed);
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
