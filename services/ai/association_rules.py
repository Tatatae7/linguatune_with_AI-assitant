# services/ai/association_rules.py
"""
Реализация ассоциативных правил (Apriori алгоритм) для поиска паттернов:
"Пользователи которые изучили X также изучали Y"

Основано на лабораторной работе №5 по рекомендательным системам.

Формулы из лабораторной:
- Support (Поддержка): supp(X) = count(X) / N
- Confidence (Достоверность): conf(A ⇒ B) = supp(A ∪ B) / supp(A)
- Lift: lift(A ⇒ B) = supp(A ∪ B) / (supp(A) × supp(B))
"""

from sqlmodel import Session, select
from typing import List, Dict, Set, Tuple, Optional
from itertools import combinations
from models.users import User
from models.songs import Song


class AprioriRule:
    """Правило ассоциации: A ⇒ B"""
    
    def __init__(self, antecedent: Set[int], consequent: int, 
                 support: float, confidence: float, lift: float):
        self.antecedent = antecedent  # Антецедент (что изучили)
        self.consequent = consequent   # Консеквент (что рекомендовать)
        self.support = support
        self.confidence = confidence
        self.lift = lift
    
    def __repr__(self):
        return f"{self.antecedent} ⇒ {self.consequent} (sup={self.support:.3f}, conf={self.confidence:.3f}, lift={self.lift:.3f})"


class AssociationRulesService:
    """Сервис для поиска ассоциативных правил в данных пользователей."""
    
    @staticmethod
    def get_all_user_transactions(db: Session) -> List[Set[int]]:
        """
        Получает все транзакции (наборы изученных песен) от всех пользователей.
        Каждая транзакция - это set с ID песен которые изучил пользователь.
        """
        users = db.exec(select(User)).all()
        transactions = []
        
        for user in users:
            if user.learned_songs and len(user.learned_songs) > 0:
                # Преобразуем список в set для удобства
                transactions.append(set(user.learned_songs))
        
        return transactions
    
    @staticmethod
    def count_itemsets(transactions: List[Set[int]], 
                       itemset: Set[int]) -> int:
        """
        Подсчитывает сколько раз itemset встречается в транзакциях.
        """
        count = 0
        for transaction in transactions:
            if itemset.issubset(transaction):
                count += 1
        return count
    
    @staticmethod
    def find_frequent_itemsets(transactions: List[Set[int]], 
                                min_support: float = 0.05) -> List[Tuple[Set[int], float]]:
        """
        Находит частые наборы песен используя Apriori алгоритм.
        
        Args:
            transactions: Список транзакций (наборов изученных песен)
            min_support: Минимальная поддержка (по умолчанию 5%)
        
        Returns:
            Список кортежей (itemset, support)
        """
        n_transactions = len(transactions)
        if n_transactions == 0:
            return []
        
        # Минимальное количество транзакций для поддержки
        min_count = int(n_transactions * min_support)
        
        # Шаг 1: Находим частые одиночные элементы (1-itemsets)
        all_songs = set()
        for transaction in transactions:
            all_songs.update(transaction)
        
        frequent_itemsets = []
        
        # Считаем поддержку для каждого элемента
        for song_id in all_songs:
            count = AssociationRulesService.count_itemsets(transactions, {song_id})
            if count >= min_count:
                support = count / n_transactions
                frequent_itemsets.append(({song_id}, support))
        
        # Шаг 2: Итеративно находим большие наборы (k-itemsets)
        k = 2
        current_frequent = [itemset for itemset, _ in frequent_itemsets]
        
        while current_frequent:
            # Генерируем кандидатов размера k
            candidates = AssociationRulesService._generate_candidates(current_frequent, k)
            
            if not candidates:
                break
            
            # Проверяем поддержку кандидатов
            new_frequent = []
            for candidate in candidates:
                count = AssociationRulesService.count_itemsets(transactions, candidate)
                if count >= min_count:
                    support = count / n_transactions
                    frequent_itemsets.append((candidate, support))
                    new_frequent.append(candidate)
            
            current_frequent = new_frequent
            k += 1
            
            # Ограничиваем размер наборов (чтобы не было слишком больших)
            if k > 5:
                break
        
        return frequent_itemsets
    
    @staticmethod
    def _generate_candidates(frequent_itemsets: List[Set[int]], 
                             k: int) -> List[Set[int]]:
        """
        Генерирует кандидатов размера k из частых itemsets размера k-1.
        Использует свойство анти-монотонности из Apriori.
        """
        candidates = []
        n = len(frequent_itemsets)
        
        for i in range(n):
            for j in range(i + 1, n):
                # Объединяем два itemsets
                union = frequent_itemsets[i] | frequent_itemsets[j]
                
                if len(union) == k:
                    # Проверяем что все подмножества частые
                    is_valid = True
                    for subset in combinations(union, k - 1):
                        if set(subset) not in frequent_itemsets:
                            is_valid = False
                            break
                    
                    if is_valid and union not in candidates:
                        candidates.append(union)
        
        return candidates
    
    @staticmethod
    def generate_rules(frequent_itemsets: List[Tuple[Set[int], float]], 
                       transactions: List[Set[int]],
                       min_confidence: float = 0.5,
                       min_lift: float = 1.0) -> List[AprioriRule]:
        """
        Генерирует ассоциативные правила из частых наборов.
        
        Args:
            frequent_itemsets: Частые наборы с поддержкой
            transactions: Транзакции для расчёта поддержки
            min_confidence: Минимальная достоверность
            min_lift: Минимальный lift
        
        Returns:
            Список правил AprioriRule
        """
        n_transactions = len(transactions)
        rules = []
        
        for itemset, _ in frequent_itemsets:
            if len(itemset) < 2:
                continue
            
            # Для каждого элемента в наборе генерируем правило
            for consequent in itemset:
                antecedent = itemset - {consequent}
                
                # Support: supp(A ∪ B)
                support_count = AssociationRulesService.count_itemsets(
                    transactions, itemset
                )
                support = support_count / n_transactions
                
                # Confidence: supp(A ∪ B) / supp(A)
                antecedent_count = AssociationRulesService.count_itemsets(
                    transactions, antecedent
                )
                if antecedent_count == 0:
                    continue
                
                confidence = support_count / antecedent_count
                
                # Lift: supp(A ∪ B) / (supp(A) × supp(B))
                # Формула из лабораторной: lift(A ⇒ B) = supp(A ∪ B) / (supp(A) × supp(B))
                # Также можно выразить через confidence: lift = confidence / supp(B)
                consequent_count = AssociationRulesService.count_itemsets(
                    transactions, {consequent}
                )
                if consequent_count == 0:
                    continue

                supp_b = consequent_count / n_transactions
                supp_a = antecedent_count / n_transactions
                
                # Избегаем деления на ноль
                if supp_a == 0 or supp_b == 0:
                    continue
                
                # Правильная формула lift: lift = supp(A,B) / (supp(A) * supp(B))
                supp_ab = support_count / n_transactions
                lift = supp_ab / (supp_a * supp_b) if (supp_a * supp_b) > 0 else 0
                
                # Фильтруем по порогам
                if confidence >= min_confidence and lift >= min_lift:
                    rule = AprioriRule(
                        antecedent=antecedent,
                        consequent=consequent,
                        support=support,
                        confidence=confidence,
                        lift=lift
                    )
                    rules.append(rule)
        
        # Сортируем по lift (чем выше lift тем лучше правило)
        rules.sort(key=lambda r: r.lift, reverse=True)
        
        return rules
    
    @staticmethod
    def get_recommendations_for_user(db: Session, 
                                      user_id: int,
                                      limit: int = 5,
                                      min_support: float = 0.05,
                                      min_confidence: float = 0.5,
                                      min_lift: float = 1.0) -> List[Dict]:
        """
        Получает рекомендации для пользователя на основе ассоциативных правил.
        
        Алгоритм:
        1. Получаем изученные песни пользователя
        2. Находим правила где антецедент ⊆ изученным песням
        3. Рекомендуюм консеквенты с высоким lift
        """
        # Получаем пользователя
        user = db.get(User, user_id)
        if not user or not user.learned_songs:
            return []
        
        learned_songs = set(user.learned_songs)
        
        # Получаем все транзакции
        transactions = AssociationRulesService.get_all_user_transactions(db)
        
        if len(transactions) < 10:
            # Недостаточно данных для ассоциативных правил
            return []
        
        # Находим частые наборы
        frequent_itemsets = AssociationRulesService.find_frequent_itemsets(
            transactions, min_support
        )
        
        # Генерируем правила
        rules = AssociationRulesService.generate_rules(
            frequent_itemsets, transactions, min_confidence, min_lift
        )
        
        # Находим подходящие правила для пользователя
        recommendations = []
        seen_songs = set()
        
        for rule in rules:
            # Если антецедент содержится в изученных песнях пользователя
            if rule.antecedent.issubset(learned_songs):
                # И консеквент ещё не изучен
                if rule.consequent not in learned_songs and rule.consequent not in seen_songs:
                    # Получаем информацию о песне
                    song = db.get(Song, rule.consequent)
                    if song:
                        recommendations.append({
                            'song_id': rule.consequent,
                            'title': song.title,
                            'artist': song.artist,
                            'language': song.language,
                            'difficulty': song.difficulty,
                            'reason': f"Пользователи с похожими предпочтениями также изучали эту песню",
                            'confidence': round(rule.confidence, 3),
                            'lift': round(rule.lift, 3),
                            'support': round(rule.support, 3),
                            'similarity_score': rule.confidence,  # Используем confidence как score
                        })
                        seen_songs.add(rule.consequent)
                        
                        if len(recommendations) >= limit:
                            break
        
        return recommendations
    
    @staticmethod
    def get_association_stats(db: Session) -> Dict:
        """Получает статистику по ассоциативным правилам."""
        transactions = AssociationRulesService.get_all_user_transactions(db)
        
        if not transactions:
            return {'error': 'No transactions found'}
        
        # Базовая статистика
        all_songs = set()
        for t in transactions:
            all_songs.update(t)
        
        avg_songs_per_user = sum(len(t) for t in transactions) / len(transactions)
        
        # Находим частые наборы
        frequent_itemsets = AssociationRulesService.find_frequent_itemsets(
            transactions, min_support=0.05
        )
        
        # Генерируем правила
        rules = AssociationRulesService.generate_rules(
            frequent_itemsets, transactions, min_confidence=0.5, min_lift=1.0
        )
        
        return {
            'total_users': len(transactions),
            'total_songs': len(all_songs),
            'avg_songs_per_user': round(avg_songs_per_user, 2),
            'frequent_itemsets_count': len(frequent_itemsets),
            'association_rules_count': len(rules),
            'top_rules': [str(r) for r in rules[:5]] if rules else []
        }
