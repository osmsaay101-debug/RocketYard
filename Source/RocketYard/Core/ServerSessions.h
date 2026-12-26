#pragma once

#include "CoreMinimal.h"
#include "Core/RocketYardTypes.h"

class AActor;
class APC_PrisonerController;

/**
 * Shared server-authoritative session & pending-offer registry (F1-01 .. F1-05).
 * Every interactive offer or mini-game creates a server-side record with owner,
 * source actor, start time, minimum completion time, and timeout.
 * Clients only send SessionId + their choice/input; the server validates and computes rewards.
 */
namespace RocketYardSessions
{
	inline int32 AllocateSessionId()
	{
		static int32 Counter = 0;
		++Counter;
		if (Counter <= 0)
		{
			Counter = 1;
		}
		return Counter;
	}

	enum class ERejectReason : uint8
	{
		None,
		NotFound,
		WrongOwner,
		WrongSource,
		Expired,
		TooFast,
	};

	struct FSessionMeta
	{
		int32 SessionId = 0;
		TWeakObjectPtr<APC_PrisonerController> Owner;
		TWeakObjectPtr<AActor> SourceActor;
		double StartTime = 0.0;
		double MinDuration = 0.0;
		double ExpireTime = 0.0; // <= 0 means no timeout

		bool IsExpired(double Now) const
		{
			return ExpireTime > 0.0 && Now > ExpireTime;
		}

		bool IsTooFast(double Now) const
		{
			return MinDuration > 0.0 && (Now - StartTime) < MinDuration;
		}

		ERejectReason Validate(const APC_PrisonerController* Player, const AActor* ExpectedSource, double Now) const
		{
			if (!Player || Owner.Get() != Player)
			{
				return ERejectReason::WrongOwner;
			}
			if (ExpectedSource && SourceActor.Get() != ExpectedSource)
			{
				return ERejectReason::WrongSource;
			}
			if (IsExpired(Now))
			{
				return ERejectReason::Expired;
			}
			if (IsTooFast(Now))
			{
				return ERejectReason::TooFast;
			}
			return ERejectReason::None;
		}
	};

	inline FString RejectReasonToTurkish(ERejectReason Reason)
	{
		switch (Reason)
		{
		case ERejectReason::NotFound:    return TEXT("Geçersiz veya kapanmış oturum.");
		case ERejectReason::WrongOwner:  return TEXT("Bu oturum sana ait değil.");
		case ERejectReason::WrongSource: return TEXT("Hedef nesne eşleşmiyor.");
		case ERejectReason::Expired:     return TEXT("Oturum süresi doldu.");
		case ERejectReason::TooFast:     return TEXT("Çok hızlı! İşlemi normal süresinde tamamla.");
		default:                         return FString();
		}
	}

	/** Pending contraband find awaiting player's Guard vs Stash choice (F1-01). */
	struct FPendingContrabandFind
	{
		FSessionMeta Meta;
		FInventoryItemData Item;
		/** G-174: where it lay; he answers from near there */
		FVector Place = FVector::ZeroVector;
	};

	/** Active work-station mini-game session (F1-02). */
	struct FWorkNodeSession
	{
		FSessionMeta Meta;
	};

	template <typename TSession>
	class TSessionStore
	{
	public:
		int32 Create(APC_PrisonerController* Owner, AActor* Source, double Now, double MinDuration, double TimeoutSeconds, TSession Data = TSession())
		{
			const int32 Id = AllocateSessionId();
			Data.Meta.SessionId = Id;
			Data.Meta.Owner = Owner;
			Data.Meta.SourceActor = Source;
			Data.Meta.StartTime = Now;
			Data.Meta.MinDuration = FMath::Max(0.0, MinDuration);
			Data.Meta.ExpireTime = TimeoutSeconds > 0.0 ? (Now + TimeoutSeconds) : 0.0;
			Sessions.Add(Id, MoveTemp(Data));
			return Id;
		}

		TSession* Find(int32 SessionId)
		{
			return Sessions.Find(SessionId);
		}

		const TSession* Find(int32 SessionId) const
		{
			return Sessions.Find(SessionId);
		}

		ERejectReason Validate(int32 SessionId, const APC_PrisonerController* Owner, const AActor* ExpectedSource, double Now, TSession*& OutSession)
		{
			OutSession = Sessions.Find(SessionId);
			if (!OutSession)
			{
				return ERejectReason::NotFound;
			}
			return OutSession->Meta.Validate(Owner, ExpectedSource, Now);
		}

		bool Consume(int32 SessionId, TSession& OutSession)
		{
			return Sessions.RemoveAndCopyValue(SessionId, OutSession);
		}

		void RemoveByOwner(const APC_PrisonerController* Owner, const AActor* OptionalSource = nullptr)
		{
			for (auto It = Sessions.CreateIterator(); It; ++It)
			{
				if (It.Value().Meta.Owner.Get() == Owner &&
					(!OptionalSource || It.Value().Meta.SourceActor.Get() == OptionalSource))
				{
					It.RemoveCurrent();
				}
			}
		}

		TArray<TSession> PruneExpired(double Now)
		{
			TArray<TSession> Expired;
			for (auto It = Sessions.CreateIterator(); It; ++It)
			{
				if (It.Value().Meta.IsExpired(Now) || !It.Value().Meta.Owner.IsValid())
				{
					Expired.Add(MoveTemp(It.Value()));
					It.RemoveCurrent();
				}
			}
			return Expired;
		}

		int32 CountActiveForSource(const AActor* Source, const APC_PrisonerController* ExcludeOwner, double Now) const
		{
			int32 Count = 0;
			for (const auto& Pair : Sessions)
			{
				const FSessionMeta& Meta = Pair.Value.Meta;
				if (Meta.SourceActor.Get() == Source &&
					Meta.Owner.Get() != ExcludeOwner &&
					Meta.Owner.IsValid() &&
					!Meta.IsExpired(Now))
				{
					++Count;
				}
			}
			return Count;
		}

		int32 Num() const { return Sessions.Num(); }

	private:
		TMap<int32, TSession> Sessions;
	};
}
