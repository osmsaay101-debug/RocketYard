#include "AI_And_Events/GuardPosts.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "Engine/World.h"
#include "EngineUtils.h"

namespace GuardPostsLocal
{
	const UDataTable* Table(TWeakObjectPtr<const UDataTable>& Kept, const TCHAR* Path, const UScriptStruct* Row)
	{
		if (!Kept.IsValid())
		{
			Kept = LoadObject<UDataTable>(nullptr, Path);
		}
		return Kept.IsValid() && Kept->GetRowStruct() == Row ? Kept.Get() : nullptr;
	}

	const UDataTable* Posts()
	{
		static TWeakObjectPtr<const UDataTable> Kept;
		return Table(Kept, TEXT("/Game/Data/DT_GuardPosts.DT_GuardPosts"), FGuardBeatRow::StaticStruct());
	}
}

const FGuardHuntRow& FGuardHuntRow::Get()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	const UDataTable* Table = GuardPostsLocal::Table(Kept, TEXT("/Game/Data/DT_GuardHunt.DT_GuardHunt"), StaticStruct());
	const FGuardHuntRow* Row = Table ? Table->FindRow<FGuardHuntRow>(TEXT("Default"), TEXT("GuardHunt"), false) : nullptr;
	static const FGuardHuntRow Built;
	return Row ? *Row : Built;
}

const FGuardBeatRow* RYGuardPosts::Find(FName Beat)
{
	const UDataTable* Table = Beat.IsNone() ? nullptr : GuardPostsLocal::Posts();
	return Table ? Table->FindRow<FGuardBeatRow>(Beat, TEXT("GuardPosts"), false) : nullptr;
}

TArray<FName> RYGuardPosts::All()
{
	const UDataTable* Table = GuardPostsLocal::Posts();
	return Table ? Table->GetRowNames() : TArray<FName>();
}

void RYGuardPosts::Man(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client || !ADormBridgeGate::Find(World))
	{
		return;
	}
	TArray<FName> Free;
	for (const FName& Beat : All())
	{
		const FGuardBeatRow* Row = Find(Beat);
		if (Row && Row->Day.Num() > 0)
		{
			Free.Add(Beat);
		}
	}
	const AAI_GuardPatrol* Like = nullptr;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		if (It->GetPost() != EGuardPost::Road || Free.Num() == 0)
		{
			continue;
		}
		Like = *It;
		if (It->GetBeat().IsNone())
		{
			const FVector Here = It->GetActorLocation();
			Free.Sort([&Here](const FName& A, const FName& B) { return FVector::DistSquared2D(Find(A)->Day[0], Here) < FVector::DistSquared2D(Find(B)->Day[0], Here); });
			It->TakeBeat(Free[0]);
		}
		Free.Remove(It->GetBeat());
	}
	if (!Like)
	{
		return; // a map without them
	}
	for (const FName& Beat : Free)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AAI_GuardPatrol* Guard = World->SpawnActor<AAI_GuardPatrol>(Like->GetClass(), FTransform(Find(Beat)->Day[0] + FVector(0.0, 0.0, 110.0)), Params))
		{
			Guard->TakeBeat(Beat);
			UE_LOG(LogTemp, Log, TEXT("[G-337] %s looks after %s"), *Guard->GetName(), *Beat.ToString());
		}
	}
}
